"""
Repairs the Milvus collections after an unclean shutdown (e.g. Docker Desktop quit before deletes
were flushed), which can bring deleted rows back:

- keeps one row per keyframe_id (the newest one: the full row with OCR/ASR), deleting older duplicates;
- with --delete, removes whole videos (frames + text units);
- flushes so the repair survives the next restart.

    python scripts/repair_milvus.py                 # report only
    python scripts/repair_milvus.py --apply         # delete duplicate rows
    python scripts/repair_milvus.py --apply --delete PHONE_TEST SEM_TEST
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import CONFIG  # noqa: E402
from backend.milvus_manager import MilvusManager  # noqa: E402
from backend.security import require_video_id  # noqa: E402


def scan_rows(collection):
    rows_by_kid = defaultdict(list)
    it = collection.query_iterator(batch_size=8000, expr="id >= 0", output_fields=["id", "keyframe_id", "video_id"])
    while True:
        batch = it.next()
        if not batch:
            it.close()
            break
        for r in batch:
            rows_by_kid[r["keyframe_id"]].append((int(r["id"]), r["video_id"]))
    return rows_by_kid


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="Actually delete (default: report only)")
    parser.add_argument("--delete", nargs="*", default=[], metavar="VIDEO_ID", help="Videos to remove completely")
    args = parser.parse_args()

    milvus = MilvusManager(CONFIG)
    milvus.ensure_collection()
    rows_by_kid = scan_rows(milvus.collection)
    total = sum(len(v) for v in rows_by_kid.values())
    stale = []
    per_video = defaultdict(int)
    for kid, rows in rows_by_kid.items():
        if len(rows) > 1:
            rows.sort()
            for pk, vid in rows[:-1]:  # keep the newest primary key
                stale.append(pk)
                per_video[vid] += 1
    print(f"{total} rows, {len(rows_by_kid)} keyframes, {len(stale)} duplicate rows")
    for vid, n in sorted(per_video.items()):
        print(f"  {vid}: {n} duplicates")

    to_delete = [require_video_id(v) for v in args.delete]
    for vid in to_delete:
        print(f"  will delete video {vid}")

    if not args.apply:
        print("Report only. Re-run with --apply to delete.")
        return
    milvus.delete_ids(stale)
    for vid in to_delete:
        milvus.delete_video(vid)
    milvus.persist()
    print(f"Deleted {len(stale)} duplicate rows and {len(to_delete)} videos; flushed.")


if __name__ == "__main__":
    main()
