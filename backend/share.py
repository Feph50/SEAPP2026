"""
Sharing helpers for the exhibition booth:
- ClipService: cuts a short MP4 clip around a search result (ffmpeg) for download on the PC or a phone.
- PhoneUploadSessions: short-lived QR tokens that let a phone on the same Wi-Fi upload a video.
- lan_base_url / qr_svg: the address a phone can reach and the QR code that encodes it.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import threading
import time
from typing import Any, Dict, List, Optional

logger = logging.getLogger("Share")

_TOKEN_RE = re.compile(r"^[A-Za-z0-9_\-]{16,64}$")


def is_valid_token(token: str) -> bool:
    return bool(_TOKEN_RE.fullmatch(token or ""))


def _env_int(name: str, default: int) -> int:
    try:
        return max(1, int(os.environ.get(name, str(default))))
    except ValueError:
        return default


def lan_ip() -> str:
    """IP of the network adapter that holds the default route (what a phone on the same Wi-Fi sees)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("10.255.255.255", 1))  # no packet is sent; only picks the outgoing adapter
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def lan_base_url(port: int) -> str:
    """SEAPP_PUBLIC_URL overrides the detected address (e.g. a hostname or a different adapter)."""
    override = os.environ.get("SEAPP_PUBLIC_URL", "").strip().rstrip("/")
    return override or f"http://{lan_ip()}:{port}"


def public_base_url(headers, port: int) -> str:
    """Address to put in a QR code for this request. Behind a tunnel (cloudflared, ngrok) the LAN IP
    is unreachable for the visitor, so use the public host they came in on."""
    override = os.environ.get("SEAPP_PUBLIC_URL", "").strip().rstrip("/")
    if override:
        return override
    host = (headers.get("x-forwarded-host") or headers.get("host") or "").split(",")[0].strip()
    proxied = any(h in headers for h in ("cf-connecting-ip", "x-forwarded-for", "x-forwarded-proto", "forwarded"))
    if proxied and host:
        proto = (headers.get("x-forwarded-proto") or "https").split(",")[0].strip()
        return f"{proto}://{host}"
    return lan_base_url(port)


def qr_svg(data: str) -> Optional[str]:
    """Inline SVG QR code, or None if the qrcode package is not installed."""
    try:
        import qrcode
        import qrcode.image.svg
    except ImportError:
        logger.warning("qrcode package missing: QR codes are disabled (pip install qrcode).")
        return None
    img = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    svg = img.to_string(encoding="unicode")
    return svg[svg.find("<svg"):] if "<svg" in svg else svg


def _fmt_mmss(ms: int) -> str:
    s = max(0, int(ms) // 1000)
    return f"{s // 60:02d}m{s % 60:02d}s"


def _fmt_clock(ms: int) -> str:
    s = max(0, int(ms) // 1000)
    return f"{s // 60}:{s % 60:02d}"


class ClipError(ValueError):
    pass


class ClipService:
    """Cuts [start_ms, end_ms] of a stored video into storage/clips/<random id>.mp4.

    Clips are re-encoded (H.264/AAC) so they start exactly at start_ms and play on any phone.
    Ids are random, so a clip link can be shared over the LAN without exposing other files.
    """

    def __init__(self, videos_dir: Path, clips_dir: Path, max_seconds: Optional[int] = None,
                 ttl_seconds: int = 3600, max_parallel: int = 2):
        self.videos_dir = Path(videos_dir)
        self.clips_dir = Path(clips_dir)
        self.max_seconds = max_seconds or _env_int("SEAPP_MAX_CLIP_SECONDS", 180)
        self.ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._slots = threading.BoundedSemaphore(max_parallel)
        self._clips: Dict[str, Dict[str, Any]] = {}
        self._by_range: Dict[tuple, str] = {}
        self._durations: Dict[tuple, int] = {}
        # Clip ids live in memory only, so files left by a previous run can never be served again.
        if self.clips_dir.exists():
            for old in self.clips_dir.glob("*.mp4"):
                old.unlink(missing_ok=True)

    def _cleanup_locked(self) -> None:
        now = time.time()
        for clip_id, meta in list(self._clips.items()):
            if now - meta["created"] > self.ttl_seconds:
                Path(meta["path"]).unlink(missing_ok=True)
                self._clips.pop(clip_id, None)
                self._by_range.pop(meta["range_key"], None)

    def _duration_ms(self, src: Path) -> int:
        """Video length via ffprobe (cached per file version); 0 if it cannot be read."""
        stat = src.stat()
        key = (str(src), stat.st_mtime_ns, stat.st_size)
        cached = self._durations.get(key)
        if cached is not None:
            return cached
        try:
            out = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                capture_output=True, text=True, timeout=30,
            )
            duration = int(float(out.stdout.strip()) * 1000)
        except Exception:
            duration = 0
        self._durations[key] = duration
        return duration

    def _ffmpeg_cmd(self, src: Path, out: Path, start_ms: int, end_ms: int) -> List[str]:
        return [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-ss", f"{start_ms / 1000:.3f}", "-i", str(src), "-t", f"{(end_ms - start_ms) / 1000:.3f}",
            "-map", "0:v:0", "-map", "0:a:0?",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out),
        ]

    def create(self, video_id: str, start_ms: int, end_ms: int) -> Dict[str, Any]:
        """video_id must already be validated. Returns {clip_id, filename, duration_ms}."""
        start_ms, end_ms = int(start_ms), int(end_ms)
        if start_ms < 0 or end_ms <= start_ms:
            raise ClipError("Điểm kết thúc phải sau điểm bắt đầu")
        if end_ms - start_ms > self.max_seconds * 1000:
            raise ClipError(f"Đoạn clip dài tối đa {self.max_seconds} giây")
        if end_ms - start_ms < 1000:
            raise ClipError("Đoạn clip phải dài ít nhất 1 giây")
        src = self.videos_dir / f"{video_id}.mp4"
        if not src.exists():
            raise FileNotFoundError(video_id)
        duration_ms = self._duration_ms(src)
        if duration_ms:
            if start_ms > duration_ms - 1000:  # leave at least 1 s of video
                raise ClipError(f"Điểm bắt đầu nằm sau cuối video (video dài {_fmt_clock(duration_ms)})")
            end_ms = min(end_ms, duration_ms)  # a clip running past the end just stops there

        range_key = (video_id, start_ms, end_ms)
        with self._lock:
            self._cleanup_locked()
            existing = self._by_range.get(range_key)
            if existing and Path(self._clips[existing]["path"]).exists():
                return self.public_info(existing)

        self.clips_dir.mkdir(parents=True, exist_ok=True)
        clip_id = secrets.token_urlsafe(16)
        out = self.clips_dir / f"{clip_id}.mp4"
        started = time.perf_counter()
        with self._slots:
            proc = subprocess.run(self._ffmpeg_cmd(src, out, start_ms, end_ms),
                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=600)
        if proc.returncode != 0 or not out.exists() or out.stat().st_size == 0:
            out.unlink(missing_ok=True)
            err = proc.stderr.decode("utf-8", errors="ignore").strip()[-300:]
            raise RuntimeError(f"ffmpeg không cắt được clip: {err}")
        logger.info("Cut clip %s [%d-%d ms] in %.1fs", video_id, start_ms, end_ms, time.perf_counter() - started)

        meta = {
            "path": str(out),
            "filename": f"{video_id}_{_fmt_mmss(start_ms)}-{_fmt_mmss(end_ms)}.mp4",
            "duration_ms": end_ms - start_ms,
            "size_bytes": out.stat().st_size,
            "created": time.time(),
            "range_key": range_key,
        }
        with self._lock:
            self._clips[clip_id] = meta
            self._by_range[range_key] = clip_id
        return self.public_info(clip_id)

    def public_info(self, clip_id: str) -> Dict[str, Any]:
        meta = self._clips[clip_id]
        return {"clip_id": clip_id, "filename": meta["filename"], "duration_ms": meta["duration_ms"],
                "size_bytes": meta["size_bytes"]}

    def get(self, clip_id: str) -> Optional[Dict[str, Any]]:
        if not is_valid_token(clip_id):
            return None
        with self._lock:
            self._cleanup_locked()
            meta = self._clips.get(clip_id)
        if not meta or not Path(meta["path"]).exists():
            return None
        return meta


class PhoneUploadError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class PhoneUploadSessions:
    """A QR code holds a random token; the token allows a few uploads for a limited time."""

    def __init__(self, ttl_seconds: Optional[int] = None, max_uploads: Optional[int] = None):
        self.ttl_seconds = ttl_seconds or _env_int("SEAPP_PHONE_UPLOAD_TTL_MIN", 30) * 60
        self.max_uploads = max_uploads or _env_int("SEAPP_PHONE_UPLOAD_MAX", 3)
        self.max_bytes = _env_int("SEAPP_PHONE_UPLOAD_MB", 500) * 1024 * 1024
        self._lock = threading.Lock()
        self._sessions: Dict[str, Dict[str, Any]] = {}

    def create(self) -> Dict[str, Any]:
        token = secrets.token_urlsafe(16)
        now = time.time()
        with self._lock:
            for t, s in list(self._sessions.items()):
                if s["expires_at"] < now:
                    self._sessions.pop(t, None)
            self._sessions[token] = {"expires_at": now + self.ttl_seconds, "used": 0, "jobs": []}
        return {"token": token, **self.status(token)}

    def _get(self, token: str) -> Dict[str, Any]:
        session = self._sessions.get(token) if is_valid_token(token) else None
        if not session:
            raise PhoneUploadError(404, "Mã QR không hợp lệ. Hãy quét lại mã mới trên máy trình diễn.")
        if session["expires_at"] < time.time():
            raise PhoneUploadError(410, "Mã QR đã hết hạn. Hãy tạo mã mới trên máy trình diễn.")
        return session

    def reserve(self, token: str) -> None:
        """Counts one upload against the token before the file is received."""
        with self._lock:
            session = self._get(token)
            if session["used"] >= self.max_uploads:
                raise PhoneUploadError(429, f"Mã QR này chỉ cho tải lên {self.max_uploads} video.")
            session["used"] += 1

    def release(self, token: str) -> None:
        """Gives the upload back when it failed before a job started."""
        with self._lock:
            session = self._sessions.get(token)
            if session and session["used"] > 0:
                session["used"] -= 1

    def record_job(self, token: str, job_id: str, video_id: str) -> None:
        with self._lock:
            session = self._sessions.get(token)
            if session is not None:
                session["jobs"].append({"job_id": job_id, "video_id": video_id})

    def revoke(self, token: str) -> None:
        with self._lock:
            self._sessions.pop(token, None)

    def status(self, token: str) -> Dict[str, Any]:
        with self._lock:
            session = self._get(token)
            return {
                "expires_in": int(session["expires_at"] - time.time()),
                "remaining": self.max_uploads - session["used"],
                "max_uploads": self.max_uploads,
                "max_mb": self.max_bytes // (1024 * 1024),
                "jobs": list(session["jobs"]),
            }
