import urllib.request
import json

base_url = "http://127.0.0.1:9090"

# 1. Test video-asr
print("--- 1. Testing /video-asr/DEMO_1 ---")
with urllib.request.urlopen(f"{base_url}/video-asr/DEMO_1") as res:
    data = json.loads(res.read().decode())
    segs = data.get("segments", [])
    print(f"Total ASR segments for DEMO_1: {len(segs)}")
    for s in segs:
        print(f"  [{s['startMs']/1000:.1f}s - {s['endMs']/1000:.1f}s]: {s['text'][:60]}...")

# 2. Test frame-text for frame 26 (0:42)
print("\n--- 2. Testing /frame-text/DEMO_1_0026 ---")
with urllib.request.urlopen(f"{base_url}/frame-text/DEMO_1_0026") as res:
    data = json.loads(res.read().decode())
    print("keyframe_id:", data.get("keyframe_id"))
    print("ocr_text:", repr(data.get("ocr_text")))
    print("asr_text:", repr(data.get("asr_text")[:60] if data.get("asr_text") else ""))

# 3. Test OCR Search for AirPower (case-insensitive test)
for q in ["AirPower", "airpower", "AIRPOWER"]:
    req = urllib.request.Request(
        f"{base_url}/api/search",
        data=json.dumps({"ocr_query": q, "video_id": "DEMO_1"}).encode(),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as res:
        hits = json.loads(res.read().decode()).get("results", [])
        print(f"\n--- 3. Search ocr_query='{q}' (video_id=DEMO_1) -> {len(hits)} hits ---")
        for h in hits[:3]:
            print(f"  {h['keyframe_id']} ({h['timestamp_ms']/1000:.1f}s): {repr(h.get('ocr_text', ''))}")

# 4. Test ASR Search
for q in ["apple", "desk", "power"]:
    req = urllib.request.Request(
        f"{base_url}/api/search",
        data=json.dumps({"asr_query": q, "video_id": "DEMO_1"}).encode(),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as res:
        hits = json.loads(res.read().decode()).get("results", [])
        print(f"\n--- 4. Search asr_query='{q}' (video_id=DEMO_1) -> {len(hits)} hits ---")
        for h in hits[:2]:
            print(f"  {h['keyframe_id']} ({h['timestamp_ms']/1000:.1f}s): {repr(h.get('asr_text', '')[:60])}...")
