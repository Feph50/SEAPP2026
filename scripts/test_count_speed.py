import time
from pymilvus import connections, Collection

connections.connect(host="127.0.0.1", port=19530)
col = Collection("seapp_video_moments")
col.load()

for i in range(3):
    t0 = time.perf_counter()
    res = col.query(expr="id >= 0", output_fields=["count(*)"])
    t_query = (time.perf_counter() - t0) * 1000
    print(f"Run {i+1}: count={res[0]['count(*)']} (took {t_query:.2f}ms)")
