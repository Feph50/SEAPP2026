"""
Builds and indexes "text units" for meaning-based search:
- one unit per ASR segment (exact start/end, linked to the keyframe on screen),
- one unit per distinct on-screen OCR text (consecutive repeats of the same slide/caption merged).
"""

from __future__ import annotations

from bisect import bisect_right
import logging
import re
from typing import Any, Dict, List, Optional, Sequence

from .lecture import strip_normalized
from .text_norm import fold_text

logger = logging.getLogger("TextUnits")

MAX_UNIT_CHARS = 1000
_WORD_RE = re.compile(r"\w+", re.UNICODE)


def truncate_utf8(text: str, max_bytes: int = 4000) -> str:
    data = text.encode("utf-8")
    if len(data) <= max_bytes:
        return text
    return data[:max_bytes].decode("utf-8", errors="ignore")


def content_key(text: str) -> str:
    """Accent-folded words that contain letters; clocks, counters and symbols are ignored."""
    return " ".join(w for w in _WORD_RE.findall(fold_text(text)) if len(w) > 1 and any(c.isalpha() and c != "_" for c in w) and not any(c.isdigit() for c in w))


def similar_keys(a: str, b: str, threshold: float = 0.7) -> bool:
    """Word-overlap (Jaccard) test that tolerates OCR noise such as "Iceland" vs "Icelan"."""
    if a == b:
        return True
    wa, wb = set(a.split()), set(b.split())
    if not wa or not wb:
        return False
    return len(wa & wb) / len(wa | wb) >= threshold


def _meaningful(text: str, min_words: int = 2) -> bool:
    return len(content_key(text).split()) >= min_words


def build_text_units(
    video_id: str,
    keyframes: Sequence[Dict[str, Any]],
    asr_segments: Sequence[Dict[str, Any]] = (),
    ocr_by_keyframe: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    """keyframes: [{keyframe_id, timestamp_ms, frame_idx, image_path}]; ocr_by_keyframe: keyframe_id -> text."""
    ordered = sorted(keyframes, key=lambda k: int(k["timestamp_ms"]))
    if not ordered:
        return []
    starts = [int(k["timestamp_ms"]) for k in ordered]
    units: List[Dict[str, Any]] = []

    def unit(kf: Dict[str, Any], source: str, text: str, start_ms: int, end_ms: int) -> Dict[str, Any]:
        return {
            "video_id": video_id,
            "keyframe_id": kf["keyframe_id"],
            "source": source,
            "start_ms": int(start_ms),
            "end_ms": int(max(end_ms, start_ms)),
            "timestamp_ms": int(kf["timestamp_ms"]),
            "frame_idx": int(kf.get("frame_idx") or 0),
            "image_path": str(kf.get("image_path") or ""),
            "text": truncate_utf8(text[:MAX_UNIT_CHARS]),
        }

    for seg in asr_segments:
        text = strip_normalized(seg.get("text_raw") or seg.get("text"))
        if not text or not _meaningful(text):
            continue
        s_ms = int(seg["start_ms"])
        kf = ordered[max(0, bisect_right(starts, s_ms) - 1)]  # keyframe on screen when it is said
        units.append(unit(kf, "asr", text, s_ms, int(seg.get("end_ms") or s_ms)))

    if ocr_by_keyframe:
        prev_fold = None
        current: Optional[Dict[str, Any]] = None
        for kf in ordered:
            text = strip_normalized(ocr_by_keyframe.get(kf["keyframe_id"], ""))
            folded = content_key(text) if text else ""
            if current is not None:
                current["end_ms"] = int(kf["timestamp_ms"])
            if not text or not _meaningful(text):
                prev_fold = None
                current = None
                continue
            if prev_fold is not None and similar_keys(folded, prev_fold):
                continue  # same caption/slide still on screen
            prev_fold = folded
            current = unit(kf, "ocr", text, int(kf["timestamp_ms"]), int(kf["timestamp_ms"]))
            units.append(current)
    return units


def index_text_units(units: List[Dict[str, Any]], embedder, milvus, batch_size: int = 64) -> int:
    """Embeds unit texts (as E5 passages) and inserts them into the text collection."""
    if not units:
        return 0
    vectors = embedder.encode_passages([u["text"] for u in units], batch_size=batch_size)
    for u, vec in zip(units, vectors):
        u["text_vector"] = vec
    return milvus.insert_text_units(units)
