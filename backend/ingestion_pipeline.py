from __future__ import annotations

import json
import logging
from pathlib import Path
import time
from typing import Any, Callable, Dict, List, Optional
import torch

from .config import CONFIG, AppConfig
from .milvus_manager import MilvusManager
from .keyframe_extractor import KeyframeExtractor
from .asr_engine import ChunkFormerASR
from .ocr_engine import PPOCREngine
from .embedder import MetaClipEmbedder
from .text_norm import with_normalized_section

logger = logging.getLogger("VideoIngestionPipeline")


class VideoIngestionPipeline:
    """End-to-end real-time ingestion pipeline for newly uploaded videos."""

    def __init__(
        self,
        config: AppConfig = CONFIG,
        milvus_manager: Optional[MilvusManager] = None,
        embedder: Optional[MetaClipEmbedder] = None,
        ocr_engine: Optional[PPOCREngine] = None,
        asr_engine: Optional[ChunkFormerASR] = None,
        keyframe_extractor: Optional[KeyframeExtractor] = None,
    ):
        self.config = config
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
        progress_callback: Optional[Callable[[int, int, str, int], None]] = None,
    ) -> Dict[str, Any]:
        """
        Executes the full ingestion pipeline:
        1. Extract Keyframes & Timestamps (20%)
        2. Extract Audio & Run ChunkFormer ASR (40%)
        3. Run PP-OCRv6 on Keyframes (60%)
        4. Run MetaCLIP-2 Image Embedding (80%)
        5. Bulk Insert into Milvus Database (100%)
        """
        def update_progress(step: int, total: int, msg: str, pct: int):
            logger.info("[Ingestion %s] %d%% - %s", video_id, pct, msg)
            if progress_callback:
                progress_callback(step, total, msg, pct)

        started = time.time()
        update_progress(1, 5, "Đang phân tích cảnh và trích xuất Keyframes...", 10)

        # Step 1: Keyframe extraction
        keyframes = self.extractor.extract_keyframes(video_path, video_id)
        if not keyframes:
            raise RuntimeError(f"No keyframes extracted from video {video_path}")
        update_progress(1, 5, f"Trích xuất thành công {len(keyframes)} keyframes.", 25)

        # Step 2: Audio extraction and ChunkFormer ASR
        update_progress(2, 5, f"Đang trích xuất audio và nhận diện giọng nói ({asr_lang.upper()})...", 30)
        audio_wav = self.config.audio_dir / f"{video_id}.wav"
        has_audio = self.asr.extract_audio(video_path, audio_wav)

        asr_segments = []
        if has_audio and audio_wav.exists():
            try:
                asr_segments = self.asr.transcribe(audio_wav, lang=asr_lang)
            except Exception as exc:
                logger.warning("ASR failed for %s: %s. Continuing with empty ASR.", video_id, exc)

        # Map ASR text to frames based on timestamp interval [start_ms, end_ms]
        frame_asr_map = {kf["keyframe_id"]: [] for kf in keyframes}
        for seg in asr_segments:
            s_ms = seg["start_ms"]
            e_ms = seg["end_ms"]
            text = seg["text_raw"]
            for kf in keyframes:
                t_ms = kf["timestamp_ms"]
                if s_ms <= t_ms <= e_ms or (s_ms - 1000 <= t_ms <= e_ms + 1000):
                    frame_asr_map[kf["keyframe_id"]].append(text)

        update_progress(2, 5, f"Nhận diện giọng nói xong ({len(asr_segments)} câu).", 50)
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        # Step 3: Scene text detection & recognition (PP-OCRv6)
        update_progress(3, 5, f"Đang quét chữ trên khung hình ({len(keyframes)} frames)...", 55)
        full_paths = [kf["full_image_path"] for kf in keyframes]
        ocr_texts = self.ocr.process_frames(full_paths)
        update_progress(3, 5, "Nhận dạng chữ trên khung hình hoàn tất.", 75)
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        # Step 4: Visual feature embedding (MetaCLIP-2)
        update_progress(4, 5, "Đang tính toán vector đặc trưng hình ảnh MetaCLIP-2...", 80)
        embeddings = self.embedder.encode_frames(full_paths)
        update_progress(4, 5, "Trích xuất vector 512-dim hoàn tất.", 90)
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        # Step 5: Format entities and insert into Milvus
        update_progress(5, 5, "Đang lưu trữ dữ liệu vào Milvus Database...", 92)
        entities = []
        for idx, kf in enumerate(keyframes):
            asr_text_combined = " ".join(frame_asr_map.get(kf["keyframe_id"], []))
            ocr_text = ocr_texts[idx] if idx < len(ocr_texts) else ""
            vec = embeddings[idx].tolist()

            ocr_stored = with_normalized_section(ocr_text)
            asr_stored = with_normalized_section(asr_text_combined)

            entities.append({
                "video_id": video_id,
                "keyframe_id": kf["keyframe_id"],
                "timestamp_ms": int(kf["timestamp_ms"]),
                "frame_idx": int(kf["frame_idx"]),
                "image_path": kf["image_path"],
                "visual_vector": vec,
                "ocr_text": ocr_stored[:8000],
                "asr_text": asr_stored[:8000],
            })

        self.milvus.ensure_collection()
        inserted_count = self.milvus.insert_batch(entities)

        # Free GPU cache after ingestion
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        # Persist keyframes to records.sqlite for ground truth frame alignment
        records_db = self.config.group_l_artifacts_dir / "records.sqlite"
        if not records_db.exists():
            records_db = self.config.artifacts_dir / "records.sqlite"
        if records_db.exists():
            try:
                import sqlite3
                with sqlite3.connect(str(records_db)) as conn:
                    cur = conn.cursor()
                    cur.execute("SELECT MAX(row_id) FROM records")
                    res = cur.fetchone()
                    max_row = (res[0] if res and res[0] is not None else 0)
                    rows_to_insert = []
                    for i, kf in enumerate(keyframes, 1):
                        r_id = max_row + i
                        kid = kf["keyframe_id"]
                        f_idx = kf["frame_idx"]
                        t_ms = int(kf["timestamp_ms"])
                        img_p = kf["image_path"]
                        img_f = Path(img_p).name
                        s_range = kf.get("shot_range", [f_idx, f_idx])
                        rows_to_insert.append((
                            r_id, kid, video_id, i, f_idx, t_ms, img_f, img_p,
                            int(s_range[0]), int(s_range[1]), t_ms, t_ms + 2000
                        ))
                    cur.executemany(
                        "INSERT OR REPLACE INTO records (row_id, keyframe_id, video_id, shot_id, frame_idx, timestamp_ms, image_file, image_path, shot_start_frame, shot_end_frame, shot_start_ms, shot_end_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        rows_to_insert
                    )
                    conn.commit()
                logger.info("Persisted %d keyframes for %s into records.sqlite.", len(rows_to_insert), video_id)
            except Exception as e:
                logger.warning("Failed to persist keyframes to records.sqlite for %s: %s", video_id, e)

        # Persist ASR segments to asr.sqlite for speech transcript lookup
        asr_db = self.config.group_l_artifacts_dir / "asr.sqlite.bak_groupL_only"
        if not asr_db.exists():
            asr_db = self.config.artifacts_dir / "asr.sqlite"
        if asr_db.exists() and asr_segments:
            try:
                import sqlite3
                with sqlite3.connect(str(asr_db)) as conn:
                    cur = conn.cursor()
                    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('asr_segments', 'asr')")
                    t_row = cur.fetchone()
                    if t_row:
                        t_name = t_row[0]
                        if t_name == "asr_segments":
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
                                    start_rowid + s_idx + 1, kid, 1, s_ms, img_f, 0
                                ))
                            cur.executemany(
                                """
                                INSERT INTO asr_segments (
                                    video_id, segment_id, start_ms, end_ms, text_raw, text_normalized,
                                    row_id, keyframe_id, shot_id, timestamp_ms, image_file, overlap_ms
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                asr_rows
                            )
                        else:
                            asr_rows = [
                                (video_id, int(seg["start_ms"]), int(seg["end_ms"]), seg["text_raw"])
                                for seg in asr_segments
                            ]
                            cur.executemany(
                                "INSERT INTO asr (video_id, start_ms, end_ms, text) VALUES (?, ?, ?, ?)",
                                asr_rows
                            )
                        conn.commit()
                logger.info("Persisted %d ASR segments for %s into %s.", len(asr_segments), video_id, asr_db.name)
            except Exception as e:
                logger.warning("Failed to persist ASR segments to %s: %s", asr_db, e)

        elapsed = time.time() - started
        update_progress(5, 5, f"Hoàn tất! Đã nạp {inserted_count} moments vào Milvus ({elapsed:.1f}s).", 100)

        manifest = {
            "video_id": video_id,
            "video_path": str(video_path),
            "keyframes_count": len(keyframes),
            "asr_segments_count": len(asr_segments),
            "elapsed_seconds": round(elapsed, 2),
        }
        manifest_path = self.config.videos_dir / f"{video_id}_manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

        return {"manifest": manifest, "keyframes": keyframes}
