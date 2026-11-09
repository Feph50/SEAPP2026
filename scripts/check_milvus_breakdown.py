from pymilvus import connections, Collection
import json

connections.connect(host='127.0.0.1', port='19530')
col = Collection('seapp_video_moments')
print("Collection num_entities (ORM property):", col.num_entities)
res = col.query(expr="id >= 0", output_fields=["count(*)"])
print("Collection live query count(*):", res)

# Check all video_ids in batches using pagination / iterator
# PyMilvus query iterator or limit+offset
offset = 0
batch_size = 10000
all_videos = {}
while True:
    try:
        batch = col.query(expr="id >= 0", output_fields=["video_id"], limit=batch_size, offset=offset)
        if not batch:
            break
        for r in batch:
            v = r.get("video_id", "unknown")
            all_videos[v] = all_videos.get(v, 0) + 1
        offset += len(batch)
        if len(batch) < batch_size:
            break
    except Exception as e:
        print(f"Query stopped at offset {offset}: {e}")
        break

print(f"Total videos found: {len(all_videos)}")
print(f"Total rows retrieved across batches: {sum(all_videos.values())}")
for v, c in sorted(all_videos.items(), key=lambda x: -x[1])[:20]:
    print(f"  {v}: {c}")

non_l = {v: c for v, c in all_videos.items() if not v.startswith("L")}
print(f"Non-L videos: {non_l}")
