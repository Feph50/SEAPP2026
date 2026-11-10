from __future__ import annotations

from contextlib import contextmanager
import json
import logging
from pathlib import Path
import sqlite3
import threading
import time
from typing import Any, Callable, Dict, List, Optional
import numpy as np
import torch

from .config import CONFIG, AppConfig
from .milvus_manager import MilvusManager
from .keyframe_extractor import KeyframeExtractor
from .asr_engine import ChunkFormerASR
from .ocr_engine import PPOCREngine
from .embedder import MetaClipEmbedder
from .lecture import assign_segments_to_keyframes, fit_with_normalized
from .text_units import build_text_units, index_text_units

logger = logging.getLogger("VideoIngestionPipeline")

ProgressCallback = Callable[..., None]


def plan_ocr_reuse(embeddings: np.ndarray, threshold: float) -> List[int]:
    """
    For each keyframe, returns the index of the keyframe whose OCR result it should use.
    Consecutive near-identical frames (cosine >= threshold to the last OCR'd frame) reuse
    that frame's text instead of running OCR again. Embeddings are L2-normalized.
    """
    anchors: List[int] = []
    anchor = -1
    for idx in range(len(embeddings)):
        if anchor >= 0 and threshold < 1.0 and float(np.dot(embeddings[idx], embeddings[anchor])) >= threshold:
            anchors.append(anchor)
        else:
            anchor = idx
            anchors.append(idx)
    return anchors


def should_run_asr_in_parallel(config: AppConfig) -> bool:
    """ASR shares the GPU with OCR when parallel; only do it when there is room."""
    mode = str(getattr(config, "asr_parallel", "auto")).lower()
    if mode in ("1", "true", "yes", "on"):
        return True
    if mode in ("0", "false", "no", "off"):
        return False
    if not str(config.device).startswith("cuda") or not torch.cuda.is_available():
        return True  # CPU-only: models do not compete for VRAM
    try:
        return torch.cuda.get_device_properties(0).total_memory >= 8 * 2**30
    except Exception:
        return False


class VideoIngestionPipeline:
    """
    Layered ingestion for uploaded videos:
      1. keyframes  ->  2. MetaCLIP vectors, inserted right away (searchable by image)
      3. ASR (in the background when VRAM allows)  ->  4. OCR (skipping near-duplicate frames)
      5. rows re-inserted with OCR/ASR text, visual-only rows removed.
    Per-step timings are written to the manifest.
    """

    def __init__(
        self,
        config: AppConfig = CONFIG,
        milvus_manager: Optional[MilvusManager] = None,
        embedder: Optional[MetaClipEmbedder] = None,
        ocr_engine: Optional[PPOCREngine] = None,
        asr_engine: Optional[ChunkFormerASR] = None,
        keyframe_extractor: Optional[KeyframeExtractor] = None,
        text_embedder: Optional[Any] = None,
    ):
        self.config = config
        # Optional: multilingual sentence embedder for meaning-based OCR/ASR search.
        self.text_embedder = text_embedder
        self.milvus = milvus_manager or MilvusManager(config)
        self.embedder = embedder or MetaClipEmbedder(config)
        self.ocr = ocr_engine or PPOCREngine(config)
        self.asr = asr_engine or ChunkFormerASR(config)
        self.extractor = keyframe_extractor or KeyframeExtractor(config)

    def process_video(
        self,
        video_path: Path,
        video_id: str,
        asr_lang: str = "vi",
        progress_callback: Optional[ProgressCallback] = None,
    ) -> Dict[str, Any]:
        timings: Dict[str, float] = {}

        def update_progress(step: int, total: int, msg: str, pct: int, **info: Any):
            logger.info("[Ingestion %s] %d%% - %s", video_id, pct, msg)
            if progress_callback:
                progress_callback(step, total, msg, pct, **info)

        @contextmanager
        def timed(name: str):
            t0 = time.perf_counter()
            try:
                yield
            finally:
                timings[name] = round(time.perf_counter() - t0, 2)

        def free_gpu():
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

        started = time.perf_counter()
        parallel_asr = should_run_asr_in_parallel(self.config)

        # Audio extraction (ffmpeg, CPU) always overlaps keyframe extraction; ASR inference
        # also runs in this thread when the GPU has room for it next to OCR.
        audio_wav = self.config.audio_dir / f"{video_id}.wav"
        asr_state: Dict[str, Any] = {"segments": [], "has_audio": False}
        asr_go = threading.Event()

        def audio_and_asr_worker():
            try:
                with timed("audio_extract"):
                    asr_state["has_audio"] = bool(self.asr.extract_audio(video_path, audio_wav)) and audio_wav.exists()
                asr_go.wait()
                if asr_state["has_audio"] and not asr_state.get("cancel"):
                    with timed("asr"):
                        asr_state["segments"] = self.asr.transcribe(audio_wav, lang=asr_lang) or []
            except Exception as exc:
                logger.warning("ASR failed for %s: %s. Continuing with empty ASR.", video_id, exc)

        asr_thread = threading.Thread(target=audio_and_asr_worker, name=f"asr-{video_id}", daemon=True)
        asr_thread.start()

        try:
            # Step 1: Keyframes
            update_progress(1, 5, "Đang phân tích cảnh và trích xuất keyframe...", 5)
            with timed("keyframes"):
                keyframes = self.extractor.extract_keyframes(video_path, video_id)
            if not keyframes:
                raise RuntimeError(f"No keyframes extracted from video {video_path}")
            update_progress(1, 5, f"Đã trích xuất {len(keyframes)} keyframe.", 20)
            full_paths = [kf["full_image_path"] for kf in keyframes]

            # Step 2: MetaCLIP vectors -> insert now so the video is searchable by image
            update_progress(2, 5, "Đang tính vector hình ảnh MetaCLIP-2...", 25)
            with timed("metaclip"):
                embeddings = np.asarray(self.embedder.encode_frames(full_paths), dtype=np.float32)
            free_gpu()
            with timed("milvus_insert_visual"):
                self.milvus.ensure_collection()
                visual_ids = self.milvus.insert_entities(
                    [self._entity(video_id, kf, embeddings[idx], "", "") for idx, kf in enumerate(keyframes)]
                )
            self._persist_records(video_id, keyframes)
            timings["time_to_searchable"] = round(time.perf_counter() - started, 2)
            update_progress(
                2, 5,
                f"Đã tìm được bằng hình ảnh sau {timings['time_to_searchable']:.0f}s. Đang nhận dạng lời nói và chữ...",
                45,
                searchable=True,
            )
        except BaseException:
            # Never leave the ASR thread waiting if an early step fails.
            asr_state["cancel"] = True
            asr_go.set()
            raise
        if parallel_asr:
            asr_go.set()

        # Step 3: ASR. Parallel: already started above, overlaps OCR. Otherwise: run it before OCR.
        if parallel_asr:
            update_progress(3, 5, f"Đang nhận dạng lời nói ({asr_lang.upper()}) song song với chữ...", 50, searchable=True)
        else:
            update_progress(3, 5, f"Đang nhận dạng lời nói ({asr_lang.upper()})...", 50, searchable=True)
            asr_go.set()
            asr_thread.join()
            free_gpu()

        # Step 4: OCR, skipping frames nearly identical to the last OCR'd frame
        anchors = plan_ocr_reuse(embeddings, float(getattr(self.config, "ocr_reuse_similarity", 0.97)))
        unique_idx = sorted(set(anchors))
        update_progress(
            4, 5,
            f"Đang quét chữ trên {len(unique_idx)}/{len(keyframes)} khung hình (bỏ qua khung trùng)...",
            65, searchable=True,
        )
        ocr_by_idx: Dict[int, str] = {}
        with timed("ocr"):
            try:
                texts = self.ocr.process_frames([full_paths[i] for i in unique_idx])
                ocr_by_idx = {i: (texts[n] if n < len(texts) else "") for n, i in enumerate(unique_idx)}
            except Exception as exc:
                logger.warning("OCR failed for %s: %s. Continuing without OCR.", video_id, exc)
        free_gpu()

        if parallel_asr:
            update_progress(4, 5, "Đang chờ nhận dạng lời nói hoàn tất...", 82, searchable=True)
            asr_thread.join()
            free_gpu()
        asr_segments = asr_state["segments"]

        # Step 5: Replace the visual-only rows with complete rows (insert first, then delete,
        # so the video never disappears from search; search dedupes by keyframe_id).
        update_progress(5, 5, "Đang cập nhật chữ và lời nói vào Milvus...", 90, searchable=True)
        frame_asr_map = assign_segments_to_keyframes(keyframes, asr_segments)
        with timed("milvus_update_text"):
            entities = [
                self._entity(
                    video_id, kf, embeddings[idx],
                    ocr_by_idx.get(anchors[idx], ""),
                    " ".join(frame_asr_map.get(kf["keyframe_id"], [])),
                )
                for idx, kf in enumerate(keyframes)
            ]
            inserted_count = len(self.milvus.insert_entities(entities))
            self.milvus.delete_ids(visual_ids)
        self._persist_asr(video_id, keyframes, asr_segments)

        text_units_count = 0
        if self.text_embedder is not None:
            with timed("text_index"):
                try:
                    units = build_text_units(
                        video_id, keyframes, asr_segments,
                        {kf["keyframe_id"]: ocr_by_idx.get(anchors[idx], "") for idx, kf in enumerate(keyframes)},
                    )
                    text_units_count = index_text_units(units, self.text_embedder, self.milvus)
                except Exception as exc:
                    logger.warning("Text indexing failed for %s: %s. Keyword search still works.", video_id, exc)
            free_gpu()

        # Make the row replacement (and text units) durable before reporting success.
        with timed("persist"):
            self.milvus.persist()

        timings["total"] = round(time.perf_counter() - started, 2)
        update_progress(5, 5, f"Hoàn tất! Đã nạp {inserted_count} khung hình ({timings['total']:.1f}s).", 100, searchable=True)

        manifest = {
            "video_id": video_id,
            "video_path": str(video_path),
            "keyframes_count": len(keyframes),
            "asr_segments_count": len(asr_segments),
            "ocr_frames_processed": len(unique_idx),
            "ocr_frames_reused": len(keyframes) - len(unique_idx),
            "asr_parallel": parallel_asr,
            "text_units_count": text_units_count,
            "elapsed_seconds": timings["total"],
            "time_to_searchable_seconds": timings["time_to_searchable"],
            "step_seconds": timings,
        }
        manifest_path = self.config.videos_dir / f"{video_id}_manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("[Ingestion %s] step timings: %s", video_id, timings)

        return {"manifest": manifest, "keyframes": keyframes}

    @staticmethod
    def _entity(video_id: str, kf: Dict[str, Any], vector: np.ndarray, ocr_text: str, asr_text: str) -> Dict[str, Any]:
        return {
            "video_id": video_id,
            "keyframe_id": kf["keyframe_id"],
            "timestamp_ms": int(kf["timestamp_ms"]),
            "frame_idx": int(kf["frame_idx"]),
            "image_path": kf["image_path"],
            "visual_vector": np.asarray(vector, dtype=np.float32).tolist(),
            # Truncate the raw text so the accent-folded copy always fits in the 8000-char field.
            "ocr_text": fit_with_normalized(ocr_text),
            "asr_text": fit_with_normalized(asr_text),
        }

    def _persist_records(self, video_id: str, keyframes: List[Dict[str, Any]]) -> None:
        """Persists keyframes to records.sqlite for frame alignment in the player."""
        records_db = self.config.group_l_artifacts_dir / "records.sqlite"
        if not records_db.exists():
            records_db = self.config.artifacts_dir / "records.sqlite"
        if not records_db.exists():
            return
        try:
            with sqlite3.connect(str(records_db)) as conn:
                cur = conn.cursor()
                cur.execute("SELECT MAX(row_id) FROM records")
                res = cur.fetchone()
                max_row = (res[0] if res and res[0] is not None else 0)
                rows_to_insert = []
                for i, kf in enumerate(keyframes, 1):
                    f_idx = kf["frame_idx"]
                    t_ms = int(kf["timestamp_ms"])
                    img_p = kf["image_path"]
                    s_range = kf.get("shot_range", [f_idx, f_idx])
                    rows_to_insert.append((
                        max_row + i, kf["keyframe_id"], video_id, i, f_idx, t_ms, Path(img_p).name, img_p,
                        int(s_range[0]), int(s_range[1]), t_ms, t_ms + 2000,
                    ))
                cur.executemany(
                    "INSERT OR REPLACE INTO records (row_id, keyframe_id, video_id, shot_id, frame_idx, timestamp_ms, image_file, image_path, shot_start_frame, shot_end_frame, shot_start_ms, shot_end_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    rows_to_insert,
                )
                conn.commit()
            logger.info("Persisted %d keyframes for %s into records.sqlite.", len(rows_to_insert), video_id)
        except Exception as e:
            logger.warning("Failed to persist keyframes to records.sqlite for %s: %s", video_id, e)

    def _persist_asr(self, video_id: str, keyframes: List[Dict[str, Any]], asr_segments: List[Dict[str, Any]]) -> None:
        """Persists ASR segments to asr.sqlite for transcript lookup and phrase timestamps."""
        asr_db = self.config.group_l_artifacts_dir / "asr.sqlite.bak_groupL_only"
        if not asr_db.exists():
            asr_db = self.config.artifacts_dir / "asr.sqlite"
        if not asr_db.exists() or not asr_segments:
            return
        try:
            with sqlite3.connect(str(asr_db)) as conn:
                cur = conn.cursor()
                cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('asr_segments', 'asr')")
                t_row = cur.fetchone()
                if t_row:
                    if t_row[0] == "asr_segments":
                        cur.execute("SELECT MAX(segment_rowid) FROM asr_segments")
                        r_max = cur.fetchone()
                        start_rowid = (r_max[0] if r_max and r_max[0] is not None else 0)
                        asr_rows = []
                        for s_idx, seg in enumerate(asr_segments):
                            s_ms = int(seg["start_ms"])
                            e_ms = int(seg["end_ms"])
                            raw_t = seg["text_raw"]
                            norm_t = seg.get("text_normalized") or raw_t
                            best_kf = min(keyframes, key=lambda k: abs(k["timestamp_ms"] - s_ms)) if keyframes else {}
                            kid = best_kf.get("keyframe_id", f"{video_id}_{s_idx:04d}")
                            img_f = Path(best_kf.get("image_path", "")).name if best_kf else ""
                            asr_rows.append((
                                video_id, s_idx, s_ms, e_ms, raw_t, norm_t,
                                start_rowid + s_idx + 1, kid, 1, s_ms, img_f, 0,
                            ))
                        cur.executemany(
                            """
                            INSERT INTO asr_segments (
                                video_id, segment_id, start_ms, end_ms, text_raw, text_normalized,
                                row_id, keyframe_id, shot_id, timestamp_ms, image_file, overlap_ms
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            asr_rows,
                        )
                    else:
                        cur.executemany(
                            "INSERT INTO asr (video_id, start_ms, end_ms, text) VALUES (?, ?, ?, ?)",
                            [(video_id, int(s["start_ms"]), int(s["end_ms"]), s["text_raw"]) for s in asr_segments],
                        )
                    conn.commit()
            logger.info("Persisted %d ASR segments for %s into %s.", len(asr_segments), video_id, asr_db.name)
        except Exception as e:
            logger.warning("Failed to persist ASR segments to %s: %s", asr_db, e)
