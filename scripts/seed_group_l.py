#!/usr/bin/env python3
"""
Seed Group L (50 Selected Videos - 5 per batch L21..L30) precomputed artifacts into Milvus collection.

Data Sources (All inside SEAPP_2026_Website):
  - Embeddings: storage/artifacts/group_l/embeddings.npy (37,805 x 512, float32)
  - Records: storage/artifacts/group_l/records.sqlite (37,805 rows)
  - OCR: storage/artifacts/group_l/paddle_ocr.sqlite.bak_groupL_only (37,805 rows)
  - ASR: storage/artifacts/group_l/asr.sqlite.bak_groupL_only (8,432 rows)
  - Keyframes: storage/keyframes/<video_id>/ (37,805 images for 50 videos)

Usage:
  python scripts/seed_group_l.py [--limit N] [--batch-size 5000]
"""

import argparse
import logging
from pathlib import Path
import sqlite3
import sys
import time
import numpy as np

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import CONFIG
from backend.milvus_manager import MilvusManager
from backend.text_norm import with_normalized_section

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("SeedGroupL")


def seed_group_l(limit: int = 0, batch_size: int = 5000):
    group_l_dir = CONFIG.group_l_artifacts_dir
    emb_path = group_l_dir / "embeddings.npy"
    rec_path = group_l_dir / "records.sqlite"
    ocr_path = group_l_dir / "paddle_ocr.sqlite.bak_groupL_only"
    asr_path = group_l_dir / "asr.sqlite.bak_groupL_only"

    logger.info("Checking Group L source paths in %s ...", group_l_dir)
    for p in [emb_path, rec_path, ocr_path, asr_path]:
        if not p.exists():
            raise FileNotFoundError(f"Missing source file: {p}")

    logger.info("Loading embeddings mmap from %s ...", emb_path)
    embeddings = np.load(emb_path, mmap_mode="r")
    total_embeddings = len(embeddings)
    logger.info("Found %d vectors in embeddings.npy", total_embeddings)

    target_count = total_embeddings if limit <= 0 else min(limit, total_embeddings)
    logger.info("Target records to seed: %d", target_count)

    # Pre-index ASR segments by representative row_id for instant lookup
    logger.info("Loading ASR segments from %s ...", asr_path)
    asr_conn = sqlite3.connect(f"file:{asr_path}?mode=ro", uri=True)
    asr_cur = asr_conn.cursor()
    asr_cur.execute("SELECT row_id, text_raw FROM asr_segments")
    asr_map = {}
    for r_id, text in asr_cur.fetchall():
        asr_map.setdefault(r_id, []).append(text)
    asr_conn.close()
    logger.info("Mapped ASR segments to %d keyframe rows.", len(asr_map))

    # Connect to Milvus
    milvus = MilvusManager(CONFIG)
    if not milvus.connect():
        raise RuntimeError("Failed to connect to Milvus. Make sure Milvus Docker is running!")
    milvus.ensure_collection()

    rec_conn = sqlite3.connect(f"file:{rec_path}?mode=ro", uri=True)
    ocr_conn = sqlite3.connect(f"file:{ocr_path}?mode=ro", uri=True)

    rec_cur = rec_conn.cursor()
    ocr_cur = ocr_conn.cursor()

    started = time.time()
    total_inserted = 0

    for offset in range(0, target_count, batch_size):
        curr_batch_size = min(batch_size, target_count - offset)
        end_offset = offset + curr_batch_size

        # Fetch records slice
        rec_cur.execute(
            f"SELECT row_id, keyframe_id, video_id, timestamp_ms, frame_idx, image_path FROM records WHERE row_id >= {offset} AND row_id < {end_offset} ORDER BY row_id"
        )
        rec_rows = rec_cur.fetchall()

        # Fetch OCR slice
        ocr_cur.execute(
            f"SELECT row_id, ocr_text FROM ocr_frames WHERE row_id >= {offset} AND row_id < {end_offset} ORDER BY row_id"
        )
        ocr_rows = ocr_cur.fetchall()
        ocr_dict = {r[0]: r[1] for r in ocr_rows}

        batch_entities = []
        for r_row in rec_rows:
            r_id, keyframe_id, video_id, timestamp_ms, frame_idx, image_path = r_row
            ocr_text = ocr_dict.get(r_id, "") or ""
            asr_text = " ".join(asr_map.get(r_id, []))
            vec = embeddings[r_id].tolist()

            batch_entities.append({
                "video_id": str(video_id),
                "keyframe_id": str(keyframe_id),
                "timestamp_ms": int(timestamp_ms),
                "frame_idx": int(frame_idx or 0),
                "image_path": str(image_path),
                "visual_vector": vec,
                "ocr_text": with_normalized_section(ocr_text)[:8000],
                "asr_text": with_normalized_section(asr_text)[:8000],
            })

        count = milvus.insert_batch(batch_entities)
        total_inserted += count
        pct = (total_inserted / target_count) * 100.0
        elapsed = time.time() - started
        rate = total_inserted / max(0.1, elapsed)
        logger.info("Inserted %d/%d (%.1f%%) - %.1f entities/sec", total_inserted, target_count, pct, rate)

    rec_conn.close()
    ocr_conn.close()

    total_time = time.time() - started
    logger.info("Successfully seeded %d Group L records into Milvus in %.1f seconds!", total_inserted, total_time)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed Group L data into Milvus")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of frames to seed (0 = all 377,859)")
    parser.add_argument("--batch-size", type=int, default=5000, help="Batch size for Milvus insert")
    args = parser.parse_args()

    seed_group_l(limit=args.limit, batch_size=args.batch_size)
