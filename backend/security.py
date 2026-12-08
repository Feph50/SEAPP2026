"""
Input validation helpers that keep user-supplied identifiers from escaping
storage directories or altering Milvus boolean expressions.
"""

from __future__ import annotations

import ipaddress
import os
from pathlib import Path
import re

from fastapi import HTTPException, Request

# Letters, digits, underscore, dash and dot; must start with a letter/digit (rules out "." and "..").
_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,127}$")
_UNSAFE_CHARS_RE = re.compile(r"[^A-Za-z0-9_.\-]+")
_HLS_FILE_RE = re.compile(r"^(?:seg_\d{1,6}\.ts|playlist\.m3u8)$")


def is_valid_video_id(video_id: str) -> bool:
    return bool(video_id) and bool(_VIDEO_ID_RE.fullmatch(video_id)) and ".." not in video_id


def require_video_id(video_id: str) -> str:
    """Returns video_id unchanged, or raises HTTP 400 if it is not a safe identifier."""
    if not is_valid_video_id(video_id or ""):
        raise HTTPException(status_code=400, detail="Invalid video_id")
    return video_id


def sanitize_video_id(raw: str) -> str:
    """Turns an arbitrary filename/user label into a safe video_id (or '' if nothing usable remains)."""
    cleaned = _UNSAFE_CHARS_RE.sub("_", (raw or "").strip())
    cleaned = cleaned.replace("..", "_").lstrip("._-")[:128]
    return cleaned if is_valid_video_id(cleaned) else ""


def require_hls_filename(name: str) -> str:
    if not _HLS_FILE_RE.fullmatch(name or ""):
        raise HTTPException(status_code=400, detail="Invalid HLS file name")
    return name


def safe_join(base: Path, *parts: str) -> Path:
    """Joins parts under base and guarantees the resolved result stays inside base."""
    base_resolved = Path(base).resolve()
    candidate = base_resolved.joinpath(*parts).resolve()
    if candidate != base_resolved and base_resolved not in candidate.parents:
        raise HTTPException(status_code=400, detail="Invalid path")
    return candidate


def escape_milvus_str(value: str) -> str:
    """Escapes a value for use inside a double-quoted Milvus string literal."""
    return str(value).replace("\\", "\\\\").replace('"', '\\"')


def require_local_admin(request: Request) -> None:
    """Destructive endpoints are only reachable from the server machine itself,
    unless SEAPP_ALLOW_REMOTE_ADMIN=1 is set."""
    if os.environ.get("SEAPP_ALLOW_REMOTE_ADMIN") == "1":
        return
    if is_local_request(request):
        return
    raise HTTPException(status_code=403, detail="Admin action allowed from localhost only")


# Headers a reverse proxy or tunnel (cloudflared, ngrok, nginx) adds. Such a request reaches the
# server from 127.0.0.1 but comes from someone on the Internet, so it is never treated as local.
# A client can add these headers itself, but that only takes rights away from it.
_PROXY_HEADERS = ("cf-connecting-ip", "x-forwarded-for", "x-real-ip", "forwarded")


def is_local_request(request: Request) -> bool:
    if any(h in request.headers for h in _PROXY_HEADERS):
        return False
    host = request.client.host if request.client else ""
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def require_local_upload(request: Request) -> None:
    """Uploading from the booth PC itself is always fine. Other devices on the network must use a
    phone-upload QR code (token, upload count and size limits), unless SEAPP_ALLOW_REMOTE_UPLOAD=1."""
    if os.environ.get("SEAPP_ALLOW_REMOTE_UPLOAD") == "1" or is_local_request(request):
        return
    raise HTTPException(
        status_code=403,
        detail="Chỉ máy trình diễn được tải video trực tiếp. Hãy quét mã QR trên máy trình diễn để gửi từ điện thoại.",
    )
