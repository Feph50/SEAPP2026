import sys
from pathlib import Path
from collections import Counter
from pymilvus import connections, Collection

connections.connect(host="127.0.0.1", port=19530)
col = Collection("seapp_video_moments")
col.load()

print(f"Total entities (num_entities): {col.num_entities}")

# Let's count all videos in Milvus
# We can query video_id in batches or check records.sqlite
import sqlite3
for db_path in ["storage/artifacts/group_l/records.sqlite", "storage/artifacts/records.sqlite"]:
    p = Path(db_path)
    if p.exists():
        with sqlite3.connect(str(p)) as conn:
            cur = conn.cursor()
            cur.execute("SELECT count(*) FROM records")
            tot = cur.fetchone()[0]
            cur.execute("SELECT video_id, count(*) FROM records GROUP BY video_id")
            rows = cur.fetchall()
            print(f"\nDB {db_path}: total={tot}, videos count={len(rows)}")
            custom = [r for r in rows if not r[0].startswith("L")]
            print("Custom videos in records.sqlite:", custom)
            l_videos = [r for r in rows if r[0].startswith("L")]
            print(f"L videos in records.sqlite: {len(l_videos)} videos, {sum(r[1] for r in l_videos)} frames")

# Check custom videos in Milvus
for vid in ["DEMO_1", "DEMO_2", "uploaded_video"]:
    try:
        res = col.query(expr=f'video_id == "{vid}"', output_fields=["keyframe_id"], limit=2000)
        print(f"Milvus entities for '{vid}': {len(res)}")
    except Exception as e:
        print(f"Error querying {vid}: {e}")

# Check all custom video folders in storage/keyframes
kf_dir = Path("storage/keyframes")
if kf_dir.exists():
    for d in kf_dir.iterdir():
        if d.is_dir():
            jpgs = list(d.glob("*.jpg"))
            print(f"storage/keyframes/{d.name}: {len(jpgs)} jpgs")
