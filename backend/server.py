from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from collections import OrderedDict
import json
import logging
import os
from pathlib import Path
import shutil
import threading
import time
import uuid
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, BackgroundTasks, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, field_validator
import uvicorn

from .config import CONFIG, AppConfig
from .milvus_manager import MilvusManager
from .embedder import MetaClipEmbedder
from .ocr_engine import PPOCREngine
from .asr_engine import ChunkFormerASR
from .keyframe_extractor import KeyframeExtractor
from .ingestion_pipeline import VideoIngestionPipeline
from .search_service import SearchService
from .metrics import get_prometheus_payload, record_search_metrics
from .lecture import asr_db_path, build_chapters, load_asr_segments, strip_normalized
from .share import ClipError, ClipService, PhoneUploadError, PhoneUploadSessions, public_base_url, qr_svg
from .security import (
    escape_milvus_str,
    is_valid_video_id,
    require_hls_filename,
    require_local_admin,
    require_local_upload,
    require_video_id,
    safe_join,
    sanitize_video_id,
)

import subprocess

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("AppServer")

# ------------------------------------------------------------------------------
# IN-MEMORY CACHES: Triệt tiêu hoàn toàn kiểm tra tệp trên đĩa cho Keyframes
# 1. _RESOLVED_KEYFRAME_PATHS: keyframe_id -> Path tệp ảnh trên đĩa
# 2. _DIR_ENTRIES_CACHE: thư mục video -> set(tên tệp ảnh) trong thư mục đó
# ------------------------------------------------------------------------------
_KF_CACHE_LOCK = threading.Lock()
_RESOLVED_KEYFRAME_PATHS: Dict[str, Path] = {}
_DIR_ENTRIES_CACHE: Dict[Path, set[str]] = {}
_HLS_LOCK = threading.Lock()

ALLOWED_UPLOAD_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm"}
UPLOAD_CHUNK_BYTES = 4 * 1024 * 1024
MAX_TOP_K = 1000  # Milvus caps a search at 16384 hits; the service asks for 2 x top_k


def system_checks(config: AppConfig, milvus_ok: bool, milvus_stats: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Readiness checklist returned by /api/health before a demo."""
    import torch

    checks: List[Dict[str, Any]] = []
    entities = int(milvus_stats.get("total_entities", 0) or 0)
    checks.append({
        "name": "Milvus",
        "ok": milvus_ok and entities > 0,
        "detail": f"{entities:,} khung hình đã lập chỉ mục" if milvus_ok else "Không kết nối được cổng 19530 (docker compose up -d)",
    })
    if torch.cuda.is_available():
        free_b, total_b = torch.cuda.mem_get_info()
        checks.append({
            "name": "GPU",
            "ok": True,
            "detail": f"{torch.cuda.get_device_name(0)} · trống {free_b / 2**30:.1f}/{total_b / 2**30:.1f} GB",
        })
    else:
        checks.append({"name": "GPU", "ok": False, "detail": "Không có CUDA, đang chạy CPU (upload sẽ rất chậm)"})
    ffmpeg_path = shutil.which("ffmpeg")
    checks.append({"name": "FFmpeg", "ok": bool(ffmpeg_path), "detail": "Có sẵn" if ffmpeg_path else "Không tìm thấy ffmpeg trong PATH"})
    disk = shutil.disk_usage(config.storage_dir)
    checks.append({
        "name": "Ổ đĩa",
        "ok": disk.free > 5 * 2**30,
        "detail": f"Còn trống {disk.free / 2**30:.1f} GB",
    })
    return checks


def max_upload_bytes() -> int:
    """Upload size limit in bytes (SEAPP_MAX_UPLOAD_MB, default 2048 MB)."""
    try:
        limit_mb = int(os.environ.get("SEAPP_MAX_UPLOAD_MB", "2048"))
    except ValueError:
        limit_mb = 2048
    return max(1, limit_mb) * 1024 * 1024


def _get_kf_dir_entries(dir_path: Path, refresh: bool = False) -> set[str]:
    """Đọc danh sách file trong thư mục keyframe video 1 lần và cache trong RAM (O(1) set lookup).

    refresh=True đọc lại thư mục: danh sách đã cache có thể thiếu ảnh nếu được đọc lúc video còn đang nạp.
    """
    with _KF_CACHE_LOCK:
        entries = None if refresh else _DIR_ENTRIES_CACHE.get(dir_path)
    if entries is not None:
        return entries

    try:
        entries = set(os.listdir(dir_path)) if dir_path.is_dir() else set()
    except OSError:
        entries = set()

    with _KF_CACHE_LOCK:
        _DIR_ENTRIES_CACHE[dir_path] = entries
    return entries


_IMMUTABLE = {"Cache-Control": "public, max-age=31536000, immutable"}
THUMBNAIL_WIDTH = 480


def _make_thumbnail(source: Path, target: Path, width: int = THUMBNAIL_WIDTH) -> bool:
    """Write a small JPEG copy of a keyframe for result grids. Returns False if it could not."""
    try:
        from PIL import Image

        target.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(source) as img:
            img = img.convert("RGB")
            if img.width > width:
                img = img.resize((width, max(1, round(img.height * width / img.width))), Image.LANCZOS)
            tmp = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
            img.save(tmp, "JPEG", quality=82, optimize=True, progressive=True)
        os.replace(tmp, target)
        return True
    except Exception as exc:  # broken image, read-only disk, ...
        logger.warning("Thumbnail failed for %s: %s", source, exc)
        return False


class _CompressTextMiddleware:
    """Gzip pages, scripts, styles and API JSON only.

    Starlette's GZipMiddleware alone would also gzip MP4 and HLS segments,
    which breaks range requests and wastes CPU on data that does not shrink.
    """

    _SUFFIXES = (".html", ".js", ".css", ".json", ".m3u8", ".svg")

    def __init__(self, app):
        from starlette.middleware.gzip import GZipMiddleware

        self.app = app
        self.gzip = GZipMiddleware(app, minimum_size=1024, compresslevel=6)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            path = scope.get("path", "")
            if path == "/" or path.startswith("/api/") or path.endswith(self._SUFFIXES):
                if not path.startswith("/api/videos/"):
                    await self.gzip(scope, receive, send)
                    return
        await self.app(scope, receive, send)


def _invalidate_kf_cache(video_id: str, keyframes_dir: Path):
    """Xóa cache bộ nhớ khi video bị xóa."""
    with _KF_CACHE_LOCK:
        prefix = f"{video_id}_"
        keys_to_remove = [k for k in _RESOLVED_KEYFRAME_PATHS if k.startswith(prefix)]
        for k in keys_to_remove:
            _RESOLVED_KEYFRAME_PATHS.pop(k, None)
        _DIR_ENTRIES_CACHE.pop(keyframes_dir / video_id, None)


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    query: str = ""
    ocr_query: Optional[str] = ""
    asr_query: Optional[str] = ""
    video_id: Optional[str] = None
    # Text query 100, OCR 50, ASR 50; only the boxes that hold a query share the score.
    metaclip_weight: float = 1.0
    ocr_weight: float = 0.5
    asr_weight: float = 0.5
    top_k: int = 60

    @field_validator("top_k", mode="before")
    @classmethod
    def _clamp_top_k(cls, value):
        try:
            return min(MAX_TOP_K, max(1, int(value)))
        except (TypeError, ValueError):
            return 60

    @field_validator("metaclip_weight", "ocr_weight", "asr_weight", mode="before")
    @classmethod
    def _non_negative_weight(cls, value):
        try:
            return max(0.0, float(value))
        except (TypeError, ValueError):
            return 0.0
    search_mode: Optional[str] = "hybrid"
    embedding_model: Optional[str] = None
    ocr_model: Optional[str] = None


class IngestionJobManager:
    """Manages background ingestion tasks and progress tracking."""

    def __init__(self):
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def create_job(self, video_id: str) -> str:
        job_id = str(uuid.uuid4())[:8]
        with self._lock:
            self.jobs[job_id] = {
                "job_id": job_id,
                "video_id": video_id,
                "status": "pending",
                "searchable": False,
                "step": 0,
                "total_steps": 5,
                "percent": 0,
                "message": "Đang khởi tạo tác vụ...",
                "created_at": time.time(),
            }
        return job_id

    def update_job(self, job_id: str, step: int, total: int, msg: str, pct: int, searchable: Optional[bool] = None):
        with self._lock:
            if job_id in self.jobs:
                if searchable is not None:
                    # Becomes True once the video can be found by image (before OCR/ASR finish).
                    self.jobs[job_id]["searchable"] = bool(searchable)
                self.jobs[job_id].update({
                    "status": "running" if pct < 100 else "completed",
                    "step": step,
                    "total_steps": total,
                    "percent": pct,
                    "message": msg,
                })

    def fail_job(self, job_id: str, error_msg: str):
        with self._lock:
            if job_id in self.jobs:
                self.jobs[job_id].update({
                    "status": "failed",
                    "message": f"Lỗi: {error_msg}",
                })

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self.jobs.get(job_id)


class LRUFrameCache:
    """Thread-safe Least-Recently-Used (LRU) Cache for video frame timelines.
    Prevents memory bloat when scaling to thousands of videos while maintaining
    sub-millisecond (<0.05ms) timeline seeking for active and recently viewed videos.
    """
    def __init__(self, max_size: int = 300):
        self.max_size = max_size
        self._cache: OrderedDict[str, List[Dict[str, Any]]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, video_id: str) -> Optional[List[Dict[str, Any]]]:
        with self._lock:
            if video_id in self._cache:
                self._cache.move_to_end(video_id)
                return self._cache[video_id]
            return None

    def put(self, video_id: str, frames: List[Dict[str, Any]]):
        with self._lock:
            if video_id in self._cache:
                self._cache.move_to_end(video_id)
            self._cache[video_id] = frames
            if len(self._cache) > self.max_size:
                self._cache.popitem(last=False)  # evict oldest inactive entry

    def evict(self, video_id: str):
        with self._lock:
            self._cache.pop(video_id, None)

    def clear(self):
        with self._lock:
            self._cache.clear()

    def __contains__(self, video_id: str) -> bool:
        with self._lock:
            return video_id in self._cache

    def __len__(self) -> int:
        with self._lock:
            return len(self._cache)


class AppServer:
    """FastAPI Web Server for SEAPP 2026 Multimodal Video Retrieval."""

    def __init__(self, config: AppConfig = CONFIG):
        self.config = config
        @asynccontextmanager
        async def lifespan(_app: FastAPI):
            yield
            self._flush_on_shutdown()

        self.app = FastAPI(title="SEAPP 2026 Multimodal Video Search API", version="2.0.0", lifespan=lifespan)
        self.job_manager = IngestionJobManager()
        self._ingest_lock = threading.Lock()
        self._id_lock = threading.Lock()
        self._reserved_video_ids: set[str] = set()

        # Shared backend components
        self.milvus = MilvusManager(config)
        self.embedder = MetaClipEmbedder(config)
        self.ocr = PPOCREngine(config)
        self.asr = ChunkFormerASR(config)
        self.extractor = KeyframeExtractor(config)
        self.text_embedder = self._load_text_embedder()

        self.pipeline = VideoIngestionPipeline(
            config,
            milvus_manager=self.milvus,
            embedder=self.embedder,
            ocr_engine=self.ocr,
            asr_engine=self.asr,
            keyframe_extractor=self.extractor,
            text_embedder=self.text_embedder,
        )
        self._asr_segments_cache: Dict[str, List[Dict[str, Any]]] = {}
        self._chapters_cache: Dict[str, List[Dict[str, Any]]] = {}
        self.search_service = SearchService(
            config,
            milvus_manager=self.milvus,
            embedder=self.embedder,
            asr_segment_loader=self.get_asr_segments,
            text_embedder=self.text_embedder,
        )

        # Booth sharing: clips around results and QR uploads from phones on the same Wi-Fi.
        self.clips = ClipService(config.videos_dir, config.storage_dir / "clips")
        self.phone_uploads = PhoneUploadSessions()

        # Dynamic LRU In-Memory Cache for Keyframe Timelines (thread-safe, elastic)
        self.frame_cache = LRUFrameCache(max_size=300)
        self._load_frame_cache()

        self._configure_middlewares()
        self._configure_routes()
        self._mount_static()

    def _flush_on_shutdown(self) -> None:
        """Ctrl+C / normal exit: write pending Milvus inserts and deletes to disk."""
        try:
            self.milvus.persist()
            logger.info("Milvus flushed before shutdown.")
        except Exception as exc:
            logger.warning("Flush on shutdown failed: %s", exc)

    def cached_total_entities(self, max_age_s: float = 30.0) -> int:
        """Collection size for the result header; count(*) costs ~0.4 s, so it is cached briefly."""
        now = time.monotonic()
        cached = getattr(self, "_entity_count_cache", None)
        if cached and now - cached[0] < max_age_s:
            return cached[1]
        count = 0
        if hasattr(self.milvus, "get_stats"):
            try:
                count = int(self.milvus.get_stats().get("total_entities", 0) or 0)
            except Exception:
                count = 0
        self._entity_count_cache = (now, count)
        return count

    def _text_search_check(self, milvus_ok: bool) -> Dict[str, Any]:
        if self.text_embedder is None:
            return {"name": "Tìm theo nghĩa", "ok": False, "detail": "Chưa nạp model văn bản; chữ/lời nói chỉ tìm theo từ khóa"}
        try:
            units = int(self.milvus.text_unit_count()) if milvus_ok else 0
        except Exception:
            units = 0
        return {
            "name": "Tìm theo nghĩa",
            "ok": units > 0,
            "detail": f"{self.config.text_model_id.split('/')[-1]} · {units:,} đoạn chữ/lời nói"
            + ("" if units else " (chạy scripts/index_text_units.py)"),
        }

    def _load_text_embedder(self):
        """Loads the multilingual text model; search falls back to keywords only if it fails."""
        if not getattr(self.config, "semantic_text_enabled", True):
            return None
        try:
            from .text_embedder import TextEmbedder

            return TextEmbedder(self.config)
        except Exception as exc:
            logger.warning("Text embedding model unavailable (%s); OCR/ASR search uses keywords only.", exc)
            return None

    def get_asr_segments(self, video_id: str) -> List[Dict[str, Any]]:
        """Timestamped ASR segments of a video (cached; cleared when the video changes)."""
        cached = self._asr_segments_cache.get(video_id)
        if cached is None:
            db = asr_db_path(self.config.group_l_artifacts_dir, self.config.artifacts_dir)
            cached = load_asr_segments(db, video_id)
            if len(self._asr_segments_cache) > 500:
                self._asr_segments_cache.clear()
            self._asr_segments_cache[video_id] = cached
        return cached

    def forget_video_caches(self, video_id: str) -> None:
        self._asr_segments_cache.pop(video_id, None)
        self._chapters_cache.pop(video_id, None)

    def build_video_chapters(self, video_id: str) -> List[Dict[str, Any]]:
        """Automatic table of contents from slide (OCR) changes, falling back to speech for titles."""
        cached = self._chapters_cache.get(video_id)
        if cached is not None:
            return cached
        frames: List[Dict[str, Any]] = []
        try:
            hits = self.milvus.collection.query(
                expr=f'video_id == "{escape_milvus_str(video_id)}"',
                output_fields=["keyframe_id", "timestamp_ms", "ocr_text"],
                limit=16384,
            )
            frames = [
                {
                    "keyframe_id": h.get("keyframe_id"),
                    "timestamp_ms": int(h.get("timestamp_ms") or 0),
                    "ocr_text": strip_normalized(h.get("ocr_text")),
                }
                for h in hits
            ]
        except Exception as exc:
            logger.warning("Chapter frame query failed for %s: %s", video_id, exc)
        chapters = build_chapters(frames, self.get_asr_segments(video_id))
        if frames:
            self._chapters_cache[video_id] = chapters
        return chapters

    def _video_id_taken(self, video_id: str) -> bool:
        return (
            video_id in self._reserved_video_ids
            or (self.config.videos_dir / f"{video_id}.mp4").exists()
            or (self.config.videos_dir / f"{video_id}_manifest.json").exists()
            or (self.config.keyframes_dir / video_id).exists()
        )

    def _reserve_video_id(self, base_id: str) -> str:
        """Returns a video id not used by any stored or in-flight video and reserves it."""
        with self._id_lock:
            candidate = base_id[:120]
            suffix = 2
            while self._video_id_taken(candidate):
                candidate = f"{base_id[:120]}_{suffix}"
                suffix += 1
            self._reserved_video_ids.add(candidate)
            return candidate

    def _release_video_id(self, video_id: str) -> None:
        with self._id_lock:
            self._reserved_video_ids.discard(video_id)

    def _load_frame_cache(self):
        """Pre-populates LRU cache with active videos on boot for zero-latency initial experience."""
        records_db = self.config.group_l_artifacts_dir / "records.sqlite"
        if not records_db.exists():
            records_db = self.config.artifacts_dir / "records.sqlite"
        if records_db.exists():
            try:
                import sqlite3
                with sqlite3.connect(str(records_db)) as conn:
                    rows = conn.execute(
                        "SELECT keyframe_id, video_id, frame_idx, timestamp_ms, shot_id, image_file FROM records ORDER BY timestamp_ms ASC"
                    ).fetchall()
                    video_map: Dict[str, List[Dict[str, Any]]] = {}
                    for kid, vid, f_idx, t_ms, s_id, img_f in rows:
                        t_ms_int = int(t_ms or 0)
                        f_num = Path(img_f).stem if img_f else str(f_idx + 1)
                        video_map.setdefault(vid, []).append({
                            "keyframe_id": kid,
                            "video_id": vid,
                            "frame_id": f_num,
                            "shot_id": str(s_id) if s_id is not None else None,
                            "timestamp_ms": t_ms_int,
                            "timestamp_seconds": round(t_ms_int / 1000.0, 3),
                            "is_current": False,
                        })
                    for vid, frames in video_map.items():
                        self.frame_cache.put(vid, frames)
                logger.info("Pre-loaded %d videos (%d frames) into LRU timeline cache.", len(video_map), len(rows))
            except Exception as e:
                logger.warning("Failed to pre-load frame_cache from records.sqlite: %s", e)

    def ensure_hls_stream(self, video_id: str) -> Path:
        """
        Đảm bảo stream HLS (.m3u8 và .ts) tồn tại cho video_id.
        Nếu chưa có, tự động remux từ MP4 gốc bằng FFmpeg (-c copy) trong ~0.7s.
        """
        clean_vid = require_video_id(video_id[:-4] if video_id.endswith(".mp4") else video_id)
        out_dir = safe_join(self.config.hls_dir, clean_vid)
        playlist_path = out_dir / "playlist.m3u8"
        if playlist_path.exists():
            return playlist_path

        mp4_path = self.config.videos_dir / f"{clean_vid}.mp4"
        if not mp4_path.exists():
            raise HTTPException(status_code=404, detail=f"Video file '{clean_vid}.mp4' not found in storage/videos/.")

        with _HLS_LOCK:
            if playlist_path.exists():
                return playlist_path

            out_dir.mkdir(parents=True, exist_ok=True)
            temp_playlist = out_dir / "playlist_temp.m3u8"
            segment_pattern = str(out_dir / "seg_%04d.ts")

            cmd = [
                "ffmpeg", "-y",
                "-i", str(mp4_path),
                "-c", "copy",
                "-f", "hls",
                "-hls_time", "3",
                "-hls_list_size", "0",
                "-hls_segment_filename", segment_pattern,
                str(temp_playlist),
            ]
            try:
                logger.info("Generating HLS stream for %s ...", clean_vid)
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
                if temp_playlist.exists():
                    temp_playlist.replace(playlist_path)
                logger.info("HLS stream ready for %s", clean_vid)
            except Exception as e:
                logger.error("FFmpeg HLS remuxing failed for %s: %s", clean_vid, e)
                shutil.rmtree(out_dir, ignore_errors=True)
                raise HTTPException(status_code=500, detail=f"Failed to generate HLS stream: {e}")

            return playlist_path

    def accept_upload(
        self,
        background_tasks: BackgroundTasks,
        file: UploadFile,
        video_id: Optional[str],
        asr_lang: str,
        max_bytes: Optional[int] = None,
        on_job=None,
    ) -> Dict[str, Any]:
        """Streams an uploaded video to disk and queues ingestion; shared by PC and phone uploads."""
        filename = file.filename or "uploaded_video.mp4"
        if Path(filename).suffix.lower() not in ALLOWED_UPLOAD_EXTENSIONS:
            raise HTTPException(status_code=400, detail="Định dạng hỗ trợ: .mp4, .mov, .mkv, .webm")
        base_id = sanitize_video_id(video_id or Path(filename).stem)
        if not base_id:
            raise HTTPException(status_code=400, detail="Invalid video_id or file name")
        # Never overwrite or duplicate an existing video: pick a free id (name, name_2, name_3, ...).
        vid_id = self._reserve_video_id(base_id)
        save_path = self.config.videos_dir / f"{vid_id}.mp4"
        raw_path = self.config.videos_dir / f"{vid_id}_temp_raw.mp4"

        # Stream the upload to disk in chunks instead of loading the whole file into RAM.
        logger.info("Saving uploaded video %s to %s ...", vid_id, save_path)
        max_bytes = max_bytes or max_upload_bytes()
        written = 0
        try:
            with open(raw_path, "wb") as buffer:
                while True:
                    chunk = file.file.read(UPLOAD_CHUNK_BYTES)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > max_bytes:
                        raise HTTPException(
                            status_code=413,
                            detail=f"Video vượt quá giới hạn {max_bytes // (1024 * 1024)} MB",
                        )
                    buffer.write(chunk)
            if written == 0:
                raise HTTPException(status_code=400, detail="File rỗng")
        except BaseException:
            raw_path.unlink(missing_ok=True)
            self._release_video_id(vid_id)
            raise

        # Automatically optimize MP4 with faststart (place moov atom at beginning for instant zero-lag streaming)
        try:
            import subprocess
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(raw_path), "-c", "copy", "-movflags", "+faststart", str(save_path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True
            )
            if raw_path.exists():
                raw_path.unlink()
            logger.info("Applied faststart streaming optimization to uploaded video %s", vid_id)
        except Exception as e:
            logger.warning("FFmpeg faststart failed on upload for %s (%s), fallback to raw file", vid_id, e)
            if raw_path.exists():
                if save_path.exists():
                    save_path.unlink()
                raw_path.replace(save_path)

        job_id = self.job_manager.create_job(vid_id)

        def run_background_pipeline(j_id: str, v_path: Path, v_id: str, lang: str):
            try:
                def on_progress(step, total, msg, pct, searchable=None, **_info):
                    self.job_manager.update_job(j_id, step, total, msg, pct, searchable=searchable)
                    if searchable:
                        # Visual rows are in Milvus: drop stale frame/chapter caches for this id.
                        self.frame_cache.evict(v_id)
                        self.forget_video_caches(v_id)

                # One ingestion at a time: parallel jobs would fight over GPU memory.
                if not self._ingest_lock.acquire(blocking=False):
                    self.job_manager.update_job(j_id, 0, 5, "Đang chờ video trước xử lý xong...", 0)
                    self._ingest_lock.acquire()
                try:
                    res = self.pipeline.process_video(v_path, v_id, asr_lang=lang, progress_callback=on_progress)
                finally:
                    self._ingest_lock.release()
                    self.forget_video_caches(v_id)
                # Automatically slice HLS stream in background so newly uploaded video is 100% ready
                try:
                    self.ensure_hls_stream(v_id)
                    logger.info("Pre-generated HLS stream for newly ingested video %s", v_id)
                except Exception as hls_err:
                    logger.warning("Background HLS generation failed for %s (will cut on-demand when viewed): %s", v_id, hls_err)

                # Pre-load into in-memory RAM timeline cache for immediate <0.1ms playback retrieval
                if res and "keyframes" in res:
                    frames = []
                    for kf in res["keyframes"]:
                        frames.append({
                            "keyframe_id": kf["keyframe_id"],
                            "video_id": v_id,
                            "frame_id": str(kf["frame_idx"] + 1),
                            "shot_id": str(kf.get("shot_id")) if kf.get("shot_id") is not None else None,
                            "timestamp_ms": int(kf["timestamp_ms"]),
                            "timestamp_seconds": round(int(kf["timestamp_ms"]) / 1000.0, 3),
                            "is_current": False,
                        })
                    frames.sort(key=lambda x: x["timestamp_ms"])
                    self.frame_cache.put(v_id, frames)
                    logger.info("Pre-loaded %d frames for new video %s into LRU cache", len(frames), v_id)
            except Exception as exc:
                logger.error("Ingestion failed for %s: %s", v_id, exc, exc_info=True)
                self.job_manager.fail_job(j_id, str(exc))
                # A failed video has no manifest, so it would never show up in "Kho video" to be
                # deleted: remove its file, keyframes and any partial Milvus rows right away.
                cleanup = getattr(self, "_delete_video_artifacts", None)
                if cleanup is not None:
                    try:
                        cleanup(v_id)
                    except Exception as cleanup_exc:
                        logger.warning("Cleanup after failed ingestion of %s failed: %s", v_id, cleanup_exc)
            finally:
                self._release_video_id(v_id)

        background_tasks.add_task(run_background_pipeline, job_id, save_path, vid_id, asr_lang)
        if on_job is not None:
            on_job(job_id, vid_id)
        return {"status": "accepted", "job_id": job_id, "video_id": vid_id}


    def _configure_middlewares(self):
        self.app.add_middleware(_CompressTextMiddleware)
        self.app.add_middleware(
            CORSMiddleware,
            # The UI is served same-origin; only allow explicit extra origins (comma-separated env var).
            allow_origins=[o.strip() for o in os.environ.get("SEAPP_CORS_ORIGINS", "").split(",") if o.strip()],
            allow_credentials=False,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    def _mount_static(self):
        # Mount storage/keyframes for image thumbnails
        keyframes_path = self.config.keyframes_dir
        if keyframes_path.exists():
            self.app.mount("/storage/keyframes", StaticFiles(directory=str(keyframes_path)), name="keyframes")

        # Mount frontend directory for /static legacy paths and root fallback
        frontend_path = self.config.frontend_dir
        if frontend_path.exists():
            self.app.mount("/static", StaticFiles(directory=str(frontend_path)), name="frontend_static")
            self.app.mount("/", StaticFiles(directory=str(frontend_path), html=True), name="frontend_root")

    def _configure_routes(self):
        @self.app.get("/")
        def serve_index():
            index_path = self.config.frontend_dir / "index.html"
            if index_path.exists():
                return FileResponse(index_path)
            return JSONResponse({"status": "ok", "message": "SEAPP 2026 Video Retrieval Backend Active"})

        @self.app.get("/favicon.ico")
        def favicon():
            return Response(status_code=204)

        @self.app.get("/correct-submission-sound.mp3")
        def silent_sound():
            return Response(status_code=204)

        def resolve_keyframe(keyframe_id: str) -> Path:
            # 1. Instantaneous in-memory path cache lookup (< 0.001ms)
            with _KF_CACHE_LOCK:
                cached_path = _RESOLVED_KEYFRAME_PATHS.get(keyframe_id)
            if cached_path is not None:
                return cached_path

            # 2. Fast O(1) set lookup in RAM
            parts = keyframe_id.rsplit("_", 1)
            if len(parts) == 2:
                vid, f_num = parts[0], parts[1]
                if not is_valid_video_id(vid):
                    raise HTTPException(status_code=404, detail="Keyframe image not found")
                v_dir = safe_join(self.config.keyframes_dir, vid)

                def find_name(entries: set[str]) -> Optional[str]:
                    if f"{f_num}.jpg" in entries:
                        return f"{f_num}.jpg"
                    if f_num.isdigit():
                        num = int(f_num)
                        for fmt in (f"{num:03d}.jpg", f"{num:05d}.jpg", f"k_{num:05d}.jpg", f"{num}.jpg"):
                            if fmt in entries:
                                return fmt
                    return None

                target_name = find_name(_get_kf_dir_entries(v_dir))
                if target_name is None:
                    # The cached listing may predate this keyframe (read while the video was still being ingested).
                    target_name = find_name(_get_kf_dir_entries(v_dir, refresh=True))

                if target_name is not None:
                    found_path = v_dir / target_name
                    with _KF_CACHE_LOCK:
                        if len(_RESOLVED_KEYFRAME_PATHS) < 100_000:
                            _RESOLVED_KEYFRAME_PATHS[keyframe_id] = found_path
                    return found_path

            raise HTTPException(status_code=404, detail="Keyframe image not found")

        @self.app.get("/keyframe/{keyframe_id}")
        def serve_keyframe(keyframe_id: str):
            return FileResponse(resolve_keyframe(keyframe_id), media_type="image/jpeg", headers=_IMMUTABLE)

        @self.app.get("/thumbnail/{keyframe_id}")
        def serve_thumbnail(keyframe_id: str):
            source = resolve_keyframe(keyframe_id)
            thumb = self.config.thumbs_dir / source.parent.name / source.name
            if not thumb.exists() and not _make_thumbnail(source, thumb):
                thumb = source  # could not resize: send the full keyframe
            return FileResponse(thumb, media_type="image/jpeg", headers=_IMMUTABLE)

        @self.app.get("/metrics")
        def get_metrics():
            payload, content_type = get_prometheus_payload()
            return Response(content=payload, media_type=content_type)

        @self.app.get("/api/health")
        @self.app.get("/health")
        def health_check():
            milvus_ok = self.milvus.connect()
            stats = {}
            if milvus_ok:
                try:
                    stats = self.milvus.get_stats()
                except Exception as exc:
                    logger.warning("Milvus stats failed: %s", exc)
            return {
                "status": "ok" if milvus_ok else "milvus_disconnected",
                "checks": system_checks(self.config, milvus_ok, stats) + [self._text_search_check(milvus_ok)],
                "device": self.config.device,
                "gpu_dtype": self.config.gpu_dtype,
                "milvus_stats": stats,
                "embedding_models": {
                    "metaclip": {"available": True, "name": "MetaCLIP-2"},
                    "beit3": {"available": False},
                },
                "ocr_models": {
                    "union": {"available": True},
                    "ppocr": {"available": True},
                },
                "asr_available": True,
                "default_fusion_weights": {
                    "metaclip": 1.0,
                    "ocr": 0.5,
                    "asr": 0.5,
                },
            }

        @self.app.post("/api/upload")
        def upload_video(
            request: Request,
            background_tasks: BackgroundTasks,
            file: UploadFile = File(...),
            video_id: Optional[str] = Form(None),
            asr_lang: str = Form("vi"),
        ):
            require_local_upload(request)
            return self.accept_upload(background_tasks, file, video_id, asr_lang)

        # ---------------- Clips: cut and download a part of a video ----------------
        @self.app.post("/api/clips")
        def create_clip(req: Dict[str, Any], request: Request):
            vid = require_video_id(str(req.get("video_id") or ""))
            try:
                start_ms, end_ms = int(req.get("start_ms")), int(req.get("end_ms"))
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail="start_ms và end_ms phải là số")
            try:
                info = self.clips.create(vid, start_ms, end_ms)
            except ClipError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except FileNotFoundError:
                raise HTTPException(status_code=404, detail="Không tìm thấy file video")
            except Exception as exc:
                logger.error("Clip failed for %s: %s", vid, exc)
                raise HTTPException(status_code=500, detail="Không cắt được clip")
            path = f"/api/clips/{info['clip_id']}"
            phone_url = f"{public_base_url(request.headers, self.config.server_port)}{path}"
            return {**info, "download_url": path, "phone_url": phone_url, "qr_svg": qr_svg(phone_url)}

        @self.app.get("/api/clips/{clip_id}")
        def download_clip(clip_id: str):
            meta = self.clips.get(clip_id)
            if not meta:
                raise HTTPException(status_code=404, detail="Clip đã hết hạn hoặc không tồn tại")
            return FileResponse(meta["path"], media_type="video/mp4", filename=meta["filename"])

        # ---------------- Phone upload over QR ----------------
        # Whoever may upload directly may also hand out an upload QR: the booth PC always, and
        # everyone when SEAPP_ALLOW_REMOTE_UPLOAD=1 (public demo behind a tunnel).
        @self.app.post("/api/phone-upload/session")
        def create_phone_session(request: Request):
            require_local_upload(request)
            session = self.phone_uploads.create()
            url = f"{public_base_url(request.headers, self.config.server_port)}/mobile_upload.html?t={session['token']}"
            return {**session, "url": url, "qr_svg": qr_svg(url)}

        @self.app.delete("/api/phone-upload/{token}")
        def revoke_phone_session(token: str, request: Request):
            require_local_upload(request)
            self.phone_uploads.revoke(token)
            return {"status": "ok"}

        @self.app.get("/api/phone-upload/{token}")
        def phone_session_status(token: str):
            try:
                return self.phone_uploads.status(token)
            except PhoneUploadError as exc:
                raise HTTPException(status_code=exc.status, detail=exc.detail)

        @self.app.post("/api/phone-upload/{token}")
        def phone_upload(
            token: str,
            background_tasks: BackgroundTasks,
            file: UploadFile = File(...),
            asr_lang: str = Form("vi"),
        ):
            try:
                self.phone_uploads.reserve(token)
            except PhoneUploadError as exc:
                raise HTTPException(status_code=exc.status, detail=exc.detail)
            try:
                return self.accept_upload(
                    background_tasks, file, None, asr_lang if asr_lang in ("vi", "en") else "vi",
                    max_bytes=self.phone_uploads.max_bytes,
                    on_job=lambda job_id, vid: self.phone_uploads.record_job(token, job_id, vid),
                )
            except BaseException:
                self.phone_uploads.release(token)
                raise

        @self.app.get("/api/progress/{job_id}")
        def get_progress(job_id: str):
            job = self.job_manager.get_job(job_id)
            if not job:
                raise HTTPException(status_code=404, detail="Job not found")
            return job

        @self.app.post("/api/search")
        @self.app.post("/search")
        @self.app.post("/temporal-search")
        def search_videos(req: SearchRequest):
            try:
                t0_server = time.perf_counter()
                results, timings = self.search_service.execute_search(
                    query=req.query or "",
                    ocr_query=req.ocr_query or "",
                    asr_query=req.asr_query or "",
                    video_id=req.video_id,
                    metaclip_weight=req.metaclip_weight,
                    ocr_weight=req.ocr_weight,
                    asr_weight=req.asr_weight,
                    top_k=req.top_k,
                    return_timings=True,
                )
                formatted_results = []
                for hit in results:
                    h = dict(hit)
                    h.setdefault("score", h.get("final_score", 0.0))
                    h.setdefault("shot_id", str(h.get("frame_idx", 0)))
                    formatted_results.append(h)

                total_entities = self.cached_total_entities()

                t_server_total = (time.perf_counter() - t0_server) * 1000.0
                timings["total_ms"] = round(t_server_total, 2)

                record_search_metrics(
                    search_mode=req.search_mode or "hybrid",
                    has_ocr=bool(req.ocr_query or (req.query and req.ocr_weight > 0)),
                    has_asr=bool(req.asr_query or (req.query and req.asr_weight > 0)),
                    timings=timings,
                )

                return {
                    "status": "ok",
                    "total_hits": len(formatted_results),
                    "hits": formatted_results,
                    "results": formatted_results,
                    "returned": len(formatted_results),
                    "search_backend": "milvus_metaclip2",
                    "total_candidates": total_entities or len(formatted_results),
                    "timings_ms": timings,
                }
            except Exception as e:
                logger.error("Search failed for query '%s': %s", req.query, e, exc_info=True)
                raise HTTPException(status_code=500, detail=f"Lỗi tìm kiếm: {str(e)}")

        @self.app.post("/api/log-latency")
        def log_latency(req: Dict[str, Any] = {}):
            return {"status": "ok"}

        @self.app.post("/translate-query")
        def translate_query(req: Dict[str, Any]):
            text = req.get("text", "")
            return {"translation": text, "latency_ms": 1}

        @self.app.get("/frame-context/{video_id}")
        def frame_context(video_id: str, timestamp_ms: Optional[int] = None, count: int = 0):
            require_video_id(video_id)
            # 0. Instantaneous In-Memory LRU RAM Cache (< 0.05ms)
            cached_frames = self.frame_cache.get(video_id)
            if cached_frames:
                return {"frames": cached_frames}

            # 1. Central Source of Truth: Milvus Vector Database (Real-time, Dynamic & Elastic)
            if self.milvus.connect():
                try:
                    milvus_hits = self.milvus.collection.query(
                        expr=f'video_id == "{escape_milvus_str(video_id)}"',
                        output_fields=["keyframe_id", "video_id", "timestamp_ms", "frame_idx", "image_path"],
                        limit=5000,
                    )
                    if milvus_hits:
                        milvus_hits.sort(key=lambda h: h.get("timestamp_ms", 0))
                        frames = []
                        seen_kids: set = set()
                        for h in milvus_hits:
                            # During layered ingestion a keyframe briefly has two rows.
                            if h.get("keyframe_id") in seen_kids:
                                continue
                            seen_kids.add(h.get("keyframe_id"))
                            t_ms_int = int(h.get("timestamp_ms", 0))
                            t_sec = t_ms_int / 1000.0
                            kid = h.get("keyframe_id", "")
                            stem = kid.rsplit("_", 1)[-1] if "_" in kid else str(h.get("frame_idx", 0))
                            frames.append({
                                "keyframe_id": kid,
                                "video_id": video_id,
                                "frame_id": stem,
                                "shot_id": str(h.get("frame_idx", 0)),
                                "timestamp_ms": t_ms_int,
                                "timestamp_seconds": round(t_sec, 3),
                                "is_current": False,
                            })
                        self.frame_cache.put(video_id, frames)
                        return {"frames": frames}
                except Exception as exc:
                    logger.warning("Milvus frame query failed for %s: %s", video_id, exc)

            # 2. Offline / Bootstrap fallback: records.sqlite (Group L seed dataset)
            records_db = self.config.group_l_artifacts_dir / "records.sqlite"
            if not records_db.exists():
                records_db = self.config.artifacts_dir / "records.sqlite"
            if records_db.exists():
                try:
                    import sqlite3
                    with sqlite3.connect(str(records_db)) as conn:
                        rows = conn.execute(
                            "SELECT keyframe_id, frame_idx, timestamp_ms, shot_id, image_file FROM records WHERE video_id = ? ORDER BY timestamp_ms ASC",
                            (video_id,)
                        ).fetchall()
                        if rows:
                            frames = []
                            for r in rows:
                                kid, f_idx, t_ms, s_id, img_f = r
                                t_ms_int = int(t_ms or 0)
                                t_sec = t_ms_int / 1000.0
                                f_num = Path(img_f).stem if img_f else str(f_idx + 1)
                                frames.append({
                                    "keyframe_id": kid,
                                    "video_id": video_id,
                                    "frame_id": f_num,
                                    "shot_id": str(s_id) if s_id is not None else None,
                                    "timestamp_ms": t_ms_int,
                                    "timestamp_seconds": round(t_sec, 3),
                                    "is_current": False,
                                })
                            self.frame_cache.put(video_id, frames)
                            return {"frames": frames}
                except Exception as exc:
                    logger.warning("Error reading records.sqlite for %s: %s", video_id, exc)

            # 3. Fallback: Physical directory of keyframes (for unindexed videos)
            vid_dir = self.config.keyframes_dir / video_id
            if not vid_dir.exists():
                return {"frames": []}

            def _get_frame_num(p):
                stem = p.stem
                return int(stem.replace("k_", "")) if (stem.isdigit() or (stem.startswith("k_") and stem[2:].isdigit())) else 0

            frames = []
            for p in sorted(vid_dir.glob("*.jpg"), key=_get_frame_num):
                stem = p.stem
                f_num = _get_frame_num(p)
                t_sec = f_num / 25.0
                frames.append({
                    "keyframe_id": f"{video_id}_{stem}",
                    "video_id": video_id,
                    "frame_id": str(f_num),
                    "timestamp_ms": int(t_sec * 1000),
                    "timestamp_seconds": round(t_sec, 3),
                    "is_current": False,
                })
            self.frame_cache.put(video_id, frames)
            return {"frames": frames}

        @self.app.get("/shot-context/{video_id}/{shot_id}")
        def shot_context(
            video_id: str,
            shot_id: str,
            keyframe_id: Optional[str] = None,
            timestamp_ms: Optional[int] = None,
            count: int = 24,
        ):
            """One representative frame per shot around the requested shot (for the 24-shot overview)."""
            require_video_id(video_id)
            frames = frame_context(video_id).get("frames", [])
            if not frames:
                return {"video_id": video_id, "shot_id": shot_id, "frames": []}

            # First frame of each shot, in time order. Frames without shot ids act as their own shot.
            shots: List[Dict[str, Any]] = []
            seen: set[str] = set()
            for frame in frames:
                key = str(frame.get("shot_id")) if frame.get("shot_id") is not None else f"kf:{frame.get('keyframe_id')}"
                if key in seen:
                    continue
                seen.add(key)
                shots.append(frame)

            target = next((i for i, f in enumerate(shots) if str(f.get("shot_id")) == str(shot_id)), None)
            if target is None and keyframe_id:
                target = next((i for i, f in enumerate(shots) if f.get("keyframe_id") == keyframe_id), None)
            if target is None:
                t_ms = int(timestamp_ms or 0)
                target = min(range(len(shots)), key=lambda i: abs(int(shots[i].get("timestamp_ms", 0)) - t_ms))

            count = max(1, min(int(count), 96))
            start = max(0, min(target - count // 2, len(shots) - count))
            window = shots[start:start + count]
            return {
                "video_id": video_id,
                "shot_id": shot_id,
                "frames": [{**f, "is_candidate": (start + i) == target} for i, f in enumerate(window)],
            }

        @self.app.get("/frame-text/{keyframe_id}")
        def frame_text(keyframe_id: str):
            hits = self.milvus.search_text("keyframe_id", keyframe_id, limit=1)
            raw_ocr = hits[0].get("ocr_text", "") if hits else ""
            raw_asr = hits[0].get("asr_text", "") if hits else ""
            clean_ocr = raw_ocr.split("\n---NORMALIZED---\n")[0].strip()
            clean_asr = raw_asr.split("\n---NORMALIZED---\n")[0].strip()
            return {
                "keyframe_id": keyframe_id,
                "ocr": {"text": clean_ocr},
                "asr": {"text": clean_asr},
                "ocr_text": clean_ocr,
                "asr_text": clean_asr,
            }

        @self.app.get("/video-asr/{video_id}")
        def video_asr(video_id: str):
            require_video_id(video_id)
            segments = []
            try:
                for idx, seg in enumerate(self.get_asr_segments(video_id)):
                    segments.append({
                        "key": f"{video_id}_{idx}",
                        "startMs": seg["start_ms"],
                        "endMs": seg["end_ms"],
                        "start_ms": seg["start_ms"],
                        "end_ms": seg["end_ms"],
                        "text": seg["text"],
                        "text_raw": seg["text"],
                    })
            except Exception as e:
                logger.warning("Error fetching ASR for %s: %s", video_id, e)
            return {"video_id": video_id, "segments": segments}

        @self.app.get("/api/videos/{video_id}/chapters")
        def video_chapters(video_id: str):
            require_video_id(video_id)
            return {"video_id": video_id, "chapters": self.build_video_chapters(video_id)}

        @self.app.get("/api/videos")
        def list_videos():
            custom_videos = []
            for path in sorted(self.config.videos_dir.glob("*_manifest.json"), key=lambda p: p.stat().st_mtime, reverse=True):
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    data["is_custom"] = True
                    vid_id = data.get("video_id", path.stem.replace("_manifest", ""))
                    v_file = self.config.videos_dir / f"{vid_id}.mp4"
                    if v_file.exists():
                        data["file_size_mb"] = round(v_file.stat().st_size / (1024 * 1024), 2)
                    else:
                        data["file_size_mb"] = 0
                    custom_videos.append(data)
                except Exception:
                    pass

            default_video_count = 50
            records_db = self.config.group_l_artifacts_dir / "records.sqlite"
            if not records_db.exists():
                records_db = self.config.artifacts_dir / "records.sqlite"
            if records_db.exists():
                try:
                    import sqlite3
                    with sqlite3.connect(str(records_db)) as conn:
                        cur = conn.cursor()
                        cur.execute("SELECT COUNT(DISTINCT video_id) FROM records")
                        row = cur.fetchone()
                        if row and row[0] is not None:
                            default_video_count = max(0, row[0] - len(custom_videos))
                except Exception:
                    pass

            return {
                "total_videos": len(custom_videos) + default_video_count,
                "total_custom_videos": len(custom_videos),
                "total_system_videos": default_video_count,
                "custom_videos": custom_videos,
                "videos": custom_videos,
            }

        @self.app.get("/submission/queries")
        def list_submission_queries():
            return {"status": "ok", "queries": []}

        @self.app.get("/team/user/stats")
        def team_user_stats(name: str = ""):
            # Team submission tracking is a competition-only feature; SEAPP keeps no submission history.
            return {
                "user_submissions_count": 0,
                "total_team_submissions": 0,
                "personal_history": [],
                "team_history": [],
                "leaderboard": [],
            }

        @self.app.post("/team/user/sync")
        def team_user_sync(req: Dict[str, Any] = {}):
            return {"status": "ok", "drafts": {}}

        @self.app.post("/team/member")
        @self.app.post("/team/viewing")
        @self.app.post("/team/submission-feedback")
        @self.app.post("/team/note")
        @self.app.post("/team/vote")
        @self.app.post("/team/capture")
        @self.app.post("/team/clear")
        def team_noop(req: Dict[str, Any] = {}):
            return {"status": "ok"}

        def delete_video_artifacts(video_id: str):
            require_video_id(video_id)
            # 1. Delete all vectors and metadata of this video from Milvus
            try:
                self.milvus.delete_video(video_id)
            except Exception as e:
                logger.warning("Milvus deletion failed for %s: %s", video_id, e)

            # 2. Evict video from in-memory caches
            self.frame_cache.evict(video_id)
            self.forget_video_caches(video_id)

            # 3. Remove manifest if present
            m_path = self.config.videos_dir / f"{video_id}_manifest.json"
            if m_path.exists():
                m_path.unlink()

            # 4. Remove uploaded video file from storage/videos/
            v_path = self.config.videos_dir / f"{video_id}.mp4"
            if v_path.exists():
                v_path.unlink()

            # 5. Remove extracted keyframes folder
            kf_dir = self.config.keyframes_dir / video_id
            if kf_dir.exists():
                shutil.rmtree(kf_dir, ignore_errors=True)

            # 6. Remove extracted audio
            a_path = self.config.audio_dir / f"{video_id}.wav"
            if a_path.exists():
                a_path.unlink()

            # 7. Invalidate keyframe memory cache
            _invalidate_kf_cache(video_id, self.config.keyframes_dir)
            shutil.rmtree(self.config.thumbs_dir / video_id, ignore_errors=True)

            # 8. Remove HLS directory
            hls_dir = self.config.hls_dir / video_id
            if hls_dir.exists():
                shutil.rmtree(hls_dir, ignore_errors=True)

            # 9. Clean from records.sqlite
            records_db = self.config.group_l_artifacts_dir / "records.sqlite"
            if not records_db.exists():
                records_db = self.config.artifacts_dir / "records.sqlite"
            if records_db.exists():
                try:
                    import sqlite3
                    with sqlite3.connect(str(records_db)) as conn:
                        conn.execute("DELETE FROM records WHERE video_id = ?", (video_id,))
                        conn.commit()
                except Exception as e:
                    logger.warning("Failed to delete records for %s from records.sqlite: %s", video_id, e)

            # 10. Clean from asr.sqlite
            asr_db = self.config.group_l_artifacts_dir / "asr.sqlite.bak_groupL_only"
            if not asr_db.exists():
                asr_db = self.config.artifacts_dir / "asr.sqlite"
            if asr_db.exists():
                try:
                    import sqlite3
                    with sqlite3.connect(str(asr_db)) as conn:
                        for tbl in ["asr_segments", "asr"]:
                            try:
                                conn.execute(f"DELETE FROM {tbl} WHERE video_id = ?", (video_id,))
                            except Exception:
                                pass
                        conn.commit()
                except Exception as e:
                    logger.warning("Failed to delete ASR for %s from asr.sqlite: %s", video_id, e)

            logger.info("Successfully deleted all system artifacts for video %s", video_id)
            return {"status": "ok", "deleted_video_id": video_id}

        # Also used to clean up after an ingestion that failed (corrupt file, no keyframes, ...).
        self._delete_video_artifacts = delete_video_artifacts

        @self.app.delete("/api/videos/{video_id}")
        def delete_video(video_id: str, request: Request):
            require_local_admin(request)
            return delete_video_artifacts(video_id)

        @self.app.post("/api/videos/reset-custom")
        def reset_custom_videos(request: Request):
            require_local_admin(request)
            deleted = []
            for path in list(self.config.videos_dir.glob("*_manifest.json")):
                try:
                    vid_id = path.stem.replace("_manifest", "")
                    delete_video_artifacts(vid_id)
                    deleted.append(vid_id)
                except Exception as e:
                    logger.warning("Error deleting custom video %s: %s", path, e)
            return {"status": "ok", "deleted_count": len(deleted), "deleted_videos": deleted}

        @self.app.post("/api/admin/flush")
        def flush_database(request: Request):
            """Writes pending Milvus inserts/deletes to disk (used by stop_app.ps1 before shutdown)."""
            require_local_admin(request)
            self.milvus.persist()
            return {"status": "ok"}

        @self.app.post("/api/admin/reset_database")
        def reset_database(request: Request):
            """Resets the Milvus collection, removing all indexed video data."""
            require_local_admin(request)
            self.milvus.clear_all()
            self.frame_cache.clear()
            with _KF_CACHE_LOCK:
                _RESOLVED_KEYFRAME_PATHS.clear()
                _DIR_ENTRIES_CACHE.clear()
            return {"status": "ok", "message": "Database collection and cache have been completely reset."}

        @self.app.get("/hls/{video_id}/playlist.m3u8")
        def get_hls_playlist(video_id: str):
            playlist_path = self.ensure_hls_stream(video_id)
            return FileResponse(
                playlist_path,
                media_type="application/vnd.apple.mpegurl",
                headers={"Cache-Control": "public, max-age=300"},
            )

        @self.app.get("/hls/{video_id}/{segment_file:path}")
        def get_hls_segment(video_id: str, segment_file: str):
            clean_vid = require_video_id(video_id[:-4] if video_id.endswith(".mp4") else video_id)
            seg_path = safe_join(self.config.hls_dir, clean_vid, require_hls_filename(segment_file))
            if not seg_path.exists():
                raise HTTPException(status_code=404, detail="Segment not found")
            media_type = "video/MP2T" if segment_file.endswith(".ts") else "application/vnd.apple.mpegurl"
            return FileResponse(
                seg_path,
                media_type=media_type,
                headers={"Cache-Control": "public, max-age=31536000, immutable"},
            )

        @self.app.get("/videos/{video_id}")
        @self.app.get("/videos/{video_id}.mp4")
        @self.app.get("/api/videos/{video_id}/stream")
        def stream_video(video_id: str):
            clean_vid = require_video_id(video_id[:-4] if video_id.endswith(".mp4") else video_id)
            video_path = self.config.videos_dir / f"{clean_vid}.mp4"
            if not video_path.exists():
                raise HTTPException(
                    status_code=404,
                    detail=f"Video file '{clean_vid}.mp4' not found in storage/videos/."
                )
            return FileResponse(video_path, media_type="video/mp4")

    def run(self):
        logger.info("Starting SEAPP 2026 AppServer at %s:%d ...", self.config.server_host, self.config.server_port)
        uvicorn.run(self.app, host=self.config.server_host, port=self.config.server_port)


# Server instance is created lazily so that importing this module (e.g. in tests)
# does not load every neural model. `backend.server:app` still works for ASGI runners.
_server_instance: Optional[AppServer] = None


def get_server_instance() -> AppServer:
    global _server_instance
    if _server_instance is None:
        _server_instance = AppServer()
    return _server_instance


def __getattr__(name: str):
    if name == "server_instance":
        return get_server_instance()
    if name == "app":
        return get_server_instance().app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


if __name__ == "__main__":
    get_server_instance().run()
