"""
Lecture-oriented helpers (no ML imports):
- map ASR segments to the keyframe (slide) that is on screen while they are spoken,
- find the exact second a searched phrase is spoken,
- build an automatic table of contents ("chapters") from slide text changes.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from pathlib import Path
import sqlite3
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .text_norm import NORMALIZED_SEPARATOR, fold_text

# Speech that ends slightly before / starts slightly after a cut still belongs to it.
EDGE_TOLERANCE_MS = 1000


def strip_normalized(text: Optional[str]) -> str:
    return str(text or "").split(NORMALIZED_SEPARATOR)[0].strip()


def fit_with_normalized(text: str, limit_bytes: int = 8000) -> str:
    """
    Stores raw text + folded copy within `limit_bytes` UTF-8 bytes (Milvus VARCHAR max_length
    counts bytes; Vietnamese letters take 2-3 bytes) without cutting the folded copy off.
    """
    text = (text or "").strip()
    if not text:
        return ""

    def build(raw: str) -> str:
        return f"{raw}{NORMALIZED_SEPARATOR}{fold_text(raw)}"

    raw = text
    stored = build(raw)
    size = len(stored.encode("utf-8"))
    while size > limit_bytes and raw:
        # Shrink proportionally (slightly more, to converge quickly), then re-measure.
        raw = raw[: max(0, int(len(raw) * limit_bytes / size) - 8)].rstrip()
        stored = build(raw) if raw else ""
        size = len(stored.encode("utf-8"))
    return stored


def asr_db_path(group_l_dir: Path, artifacts_dir: Path) -> Path:
    path = group_l_dir / "asr.sqlite.bak_groupL_only"
    return path if path.exists() else artifacts_dir / "asr.sqlite"


def load_asr_segments(db_path: Path, video_id: str) -> List[Dict[str, Any]]:
    """Reads timestamped ASR segments of one video, ordered by start time."""
    if not db_path.exists():
        return []
    with sqlite3.connect(str(db_path)) as conn:
        try:
            rows = conn.execute(
                "SELECT start_ms, end_ms, text_raw FROM asr_segments WHERE video_id = ? ORDER BY start_ms",
                (video_id,),
            ).fetchall()
        except sqlite3.Error:
            rows = conn.execute(
                "SELECT start_ms, end_ms, text FROM asr WHERE video_id = ? ORDER BY start_ms",
                (video_id,),
            ).fetchall()
    segments = []
    for s_ms, e_ms, txt in rows:
        clean = strip_normalized(txt)
        if clean:
            segments.append({"start_ms": int(s_ms or 0), "end_ms": int(e_ms or s_ms or 0), "text": clean})
    return segments


def assign_segments_to_keyframes(
    keyframes: Sequence[Dict[str, Any]],
    segments: Iterable[Dict[str, Any]],
) -> Dict[str, List[str]]:
    """
    Each keyframe "owns" the time span until the next keyframe (a slide stays on screen until
    the next cut). A segment is attached to every keyframe whose span it overlaps, so speech
    during a long static slide is searchable from that slide, not only the second it appeared.
    """
    ordered = sorted(keyframes, key=lambda k: int(k["timestamp_ms"]))
    result: Dict[str, List[str]] = {k["keyframe_id"]: [] for k in ordered}
    if not ordered:
        return result
    starts = [int(k["timestamp_ms"]) for k in ordered]
    for seg in segments:
        s_ms = int(seg["start_ms"])
        e_ms = max(s_ms, int(seg["end_ms"]))
        text = seg.get("text_raw") or seg.get("text") or ""
        if not text:
            continue
        # Keyframe i spans [starts[i], starts[i+1]); widen the segment by the tolerance on both sides.
        first = max(0, bisect_right(starts, s_ms - EDGE_TOLERANCE_MS) - 1)
        last = max(0, bisect_right(starts, e_ms + EDGE_TOLERANCE_MS) - 1)
        for idx in range(first, last + 1):
            result[ordered[idx]["keyframe_id"]].append(text)
    return result


def find_phrase_start(
    segments: Sequence[Dict[str, Any]],
    keyword: str,
    near_ms: int,
) -> Optional[Dict[str, int]]:
    """
    Returns {start_ms, end_ms} of the segment that contains `keyword` (accent/case-insensitive)
    closest to `near_ms`, preferring segments at or after it (the slide the hit came from).
    """
    needle = fold_text(keyword)
    if not needle:
        return None
    best = None
    best_cost = None
    for seg in segments:
        folded = seg.get("_folded")
        if folded is None:
            # Cached on the segment: the same video's segments are scanned once per search hit.
            folded = seg["_folded"] = fold_text(seg.get("text", ""))
        if needle not in folded:
            continue
        s_ms = int(seg["start_ms"])
        delta = s_ms - near_ms
        cost = delta if delta >= -EDGE_TOLERANCE_MS else abs(delta) * 3
        if best_cost is None or cost < best_cost:
            best, best_cost = seg, cost
    if best is None:
        return None
    return {"start_ms": int(best["start_ms"]), "end_ms": int(best["end_ms"])}


_WORD_RE = re.compile(r"\w+", re.UNICODE)


def _tokens(text: str) -> set[str]:
    # Digits are ignored so on-screen clocks and counters do not look like a new slide.
    return {t for t in _WORD_RE.findall(fold_text(text)) if len(t) > 1 and not any(c.isdigit() for c in t)}


def _short_title(text: str, max_words: int = 10) -> str:
    words = strip_normalized(text).split()
    title = " ".join(words[:max_words])
    return f"{title}…" if len(words) > max_words else title


def _best_ocr_line(text: str) -> str:
    """Picks the most heading-like OCR line (OCR lines are joined with ' | ')."""
    best, best_score = "", 0.0
    for line in strip_normalized(text).split("|"):
        line = " ".join(line.split())
        words = line.split()
        if len(words) < 3:
            continue
        letters = sum(c.isalpha() for c in line)
        if letters / max(1, len(line.replace(" ", ""))) < 0.8:
            continue
        # Real words (2+ letters) beat OCR fragments; long lines are capped so paragraphs don't win.
        real_words = sum(1 for w in words if sum(c.isalpha() for c in w) >= 2)
        score = min(real_words, 12) + 0.5 * (real_words / len(words))
        if score > best_score:
            best, best_score = line, score
    return best


def build_chapters(
    frames: Sequence[Dict[str, Any]],
    segments: Sequence[Dict[str, Any]] = (),
    max_chapters: int = 30,
    min_chapter_ms: int = 20000,
    similarity_threshold: float = 0.5,
) -> List[Dict[str, Any]]:
    """
    Splits a video into chapters where the on-screen text changes (a new slide), then names
    each chapter after its slide text, or after what is being said when the slide has no text.

    frames: [{keyframe_id, timestamp_ms, ocr_text}], any order.
    """
    ordered = sorted(
        (f for f in frames if f.get("timestamp_ms") is not None),
        key=lambda f: int(f["timestamp_ms"]),
    )
    if not ordered:
        return []

    duration = int(ordered[-1]["timestamp_ms"])
    if segments:
        duration = max(duration, max(int(s["end_ms"]) for s in segments))
    min_len = max(min_chapter_ms, duration // max(1, max_chapters))

    def ts(frame: Dict[str, Any]) -> int:
        return int(frame["timestamp_ms"])

    boundaries: List[Dict[str, Any]] = [ordered[0]]
    cur_tokens = _tokens(ordered[0].get("ocr_text", ""))
    cur_blank = not cur_tokens
    blank_start: Optional[Dict[str, Any]] = None
    for frame in ordered[1:]:
        tokens = _tokens(frame.get("ocr_text", ""))
        long_enough = ts(frame) - ts(boundaries[-1]) >= min_len

        if not tokens:
            # A single frame with missed OCR is noise; a sustained stretch without text
            # (camera on the lecturer, a demo) becomes one chapter starting where it began.
            if cur_blank:
                continue
            if blank_start is None:
                blank_start = frame
            if ts(frame) - ts(blank_start) >= min_len // 2 and ts(blank_start) - ts(boundaries[-1]) >= min_len:
                boundaries.append(blank_start)
                cur_blank, cur_tokens = True, set()
            continue

        blank_start = None
        if cur_blank:
            if long_enough:
                boundaries.append(frame)
            cur_blank, cur_tokens = False, tokens
            continue

        union = cur_tokens | tokens
        similarity = len(cur_tokens & tokens) / len(union) if union else 1.0
        if similarity < similarity_threshold and long_enough:
            boundaries.append(frame)
        cur_tokens = tokens

    chapters: List[Dict[str, Any]] = []
    for idx, frame in enumerate(boundaries):
        start = int(frame["timestamp_ms"])
        end = int(boundaries[idx + 1]["timestamp_ms"]) if idx + 1 < len(boundaries) else duration
        title = _short_title(_best_ocr_line(frame.get("ocr_text", "")))
        source = "ocr"
        if not title:
            spoken = next((s for s in segments if int(s["end_ms"]) >= start and int(s["start_ms"]) < max(end, start + 1)), None)
            title = _short_title(spoken["text"]) if spoken else ""
            source = "asr" if title else "time"
        if chapters and title and title == chapters[-1]["title"]:
            chapters[-1]["end_ms"] = end
            continue
        chapters.append({
            "index": len(chapters) + 1,
            "start_ms": start,
            "end_ms": end,
            "keyframe_id": frame.get("keyframe_id"),
            "title": title or f"Đoạn {len(chapters) + 1}",
            "title_source": source,
        })
    for i, ch in enumerate(chapters, 1):
        ch["index"] = i
    return chapters
