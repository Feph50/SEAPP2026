from pymilvus import connections, Collection, utility

connections.connect(host="127.0.0.1", port=19530)
col = Collection("seapp_video_moments")
col.load()

print("Before flush/compact:")
print("  col.num_entities:", col.num_entities)

# Count live entities with query count(*)
res = col.query(expr="id >= 0", output_fields=["count(*)"])
print("  Live entities query count(*):", res[0]["count(*)"] if res else "None")

# Check custom videos specifically:
for v in ["DEMO_1", "DEMO_2"]:
    res_v = col.query(expr=f'video_id == "{v}"', output_fields=["count(*)"])
    print(f"  Live entities for {v}:", res_v[0]["count(*)"] if res_v else 0)

# Flush and compact
print("\nFlushing...")
col.flush()
print("Compacting...")
col.compact()
# Wait for compaction
import time
time.sleep(2)

print("\nAfter flush and compact:")
print("  col.num_entities:", col.num_entities)
res_after = col.query(expr="id >= 0", output_fields=["count(*)"])
print("  Live entities query count(*):", res_after[0]["count(*)"] if res_after else "None")
