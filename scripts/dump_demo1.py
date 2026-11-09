import json
from pymilvus import connections, Collection

connections.connect(host="127.0.0.1", port=19530)
col = Collection("seapp_video_moments")
col.load()
res = col.query(
    expr="video_id == 'DEMO_1'",
    output_fields=["keyframe_id", "timestamp_ms", "frame_idx", "ocr_text", "asr_text"],
    limit=200
)

# Sort by timestamp
res.sort(key=lambda x: x["timestamp_ms"])

with open("scripts/demo1_milvus_dump.txt", "w", encoding="utf-8") as f:
    f.write(f"Total keyframes: {len(res)}\n")
    f.write("=== OCR TEXTS ===\n")
    for r in res:
        ocr = r.get("ocr_text", "").strip()
        if ocr:
            f.write(f"[{r['keyframe_id']} | {r['timestamp_ms']/1000:.1f}s | frame {r['frame_idx']}]: {ocr}\n")
            
    f.write("\n=== ASR TEXTS ===\n")
    for r in res:
        asr = r.get("asr_text", "").strip()
        if asr:
            f.write(f"[{r['keyframe_id']} | {r['timestamp_ms']/1000:.1f}s | frame {r['frame_idx']}]: {asr}\n")

print("Dumped to scripts/demo1_milvus_dump.txt successfully")
