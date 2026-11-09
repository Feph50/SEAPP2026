"""
Builds the meaning-based search index (OCR/ASR text units + multilingual-e5 vectors) for videos
that are already in Milvus, e.g. the Group L dataset or videos uploaded before this feature.

    python scripts/index_text_units.py              # every video in records.sqlite
    python scripts/index_text_units.py --video DEMO_3

Re-running is safe: a video's existing text units are deleted before it is indexed again.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
import sqlite3
import sys
import time
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import CONFIG  # noqa: E402
from backend.lecture import asr_db_path, load_asr_segments, strip_normalized  # noqa: E402
from backend.milvus_manager import MilvusManager  # noqa: E402
from backend.security import escape_milvus_str  # noqa: E402
from backend.text_embedder import TextEmbedder  # noqa: E402
from backend.text_units import build_text_units, index_text_units  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("IndexTextUnits")


def load_keyframes(records_db: Path, only_video: str | None):
    by_video = defaultdict(list)
    with sqlite3.connect(f"file:{records_db}?mode=ro", uri=True) as conn:
        sql = "SELECT video_id, keyframe_id, timestamp_ms, frame_idx, image_path FROM records"
        args: tuple = ()
        if only_video:
            sql += " WHERE video_id = ?"
            args = (only_video,)
        for vid, kid, t_ms, f_idx, img in conn.execute(sql, args):
            by_video[vid].append({"keyframe_id": kid, "timestamp_ms": int(t_ms or 0), "frame_idx": int(f_idx or 0), "image_path": img or ""})
    return by_video


def load_ocr_sqlite(ocr_db: Path):
    ocr = {}
    if ocr_db.exists():
        with sqlite3.connect(f"file:{ocr_db}?mode=ro", uri=True) as conn:
            for kid, text in conn.execute("SELECT keyframe_id, ocr_text FROM ocr_frames"):
                if text:
                    ocr[kid] = text
    return ocr


def load_ocr_milvus(milvus: MilvusManager, video_id: str):
    rows = milvus.collection.query(
        expr=f'video_id == "{escape_milvus_str(video_id)}"',
        output_fields=["keyframe_id", "ocr_text"],
        limit=16384,
    )
    return {r["keyframe_id"]: strip_normalized(r.get("ocr_text")) for r in rows if r.get("ocr_text")}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--video", help="Only index this video id")
    args = parser.parse_args()

    group_l = CONFIG.group_l_artifacts_dir
    records_db = group_l / "records.sqlite"
    if not records_db.exists():
        records_db = CONFIG.artifacts_dir / "records.sqlite"
    asr_db = asr_db_path(group_l, CONFIG.artifacts_dir)

    started = time.perf_counter()
    milvus = MilvusManager(CONFIG)
    milvus.ensure_collection()
    milvus.ensure_text_collection()
    embedder = TextEmbedder(CONFIG)

    keyframes_by_video = load_keyframes(records_db, args.video)
    ocr_sqlite = load_ocr_sqlite(group_l / "paddle_ocr.sqlite.bak_groupL_only")
    logger.info("Indexing %d videos (%d OCR frames from SQLite).", len(keyframes_by_video), len(ocr_sqlite))

    total_units = 0
    for n, (video_id, keyframes) in enumerate(sorted(keyframes_by_video.items()), 1):
        ocr = {k["keyframe_id"]: ocr_sqlite[k["keyframe_id"]] for k in keyframes if k["keyframe_id"] in ocr_sqlite}
        if not ocr:
            ocr = load_ocr_milvus(milvus, video_id)  # uploaded videos keep OCR only in Milvus
        units = build_text_units(video_id, keyframes, load_asr_segments(asr_db, video_id), ocr)
        milvus.text_collection.delete(f'video_id == "{escape_milvus_str(video_id)}"')
        count = index_text_units(units, embedder, milvus)
        total_units += count
        logger.info("[%d/%d] %s: %d text units", n, len(keyframes_by_video), video_id, count)

    milvus.text_collection.flush()
    logger.info("Indexed %d text units in %.1fs.", total_units, time.perf_counter() - started)


if __name__ == "__main__":
    main()
