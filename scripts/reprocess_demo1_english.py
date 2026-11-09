import sys
from pathlib import Path
import sqlite3
import json

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import CONFIG
from backend.asr_engine import ChunkFormerASR
from backend.milvus_manager import MilvusManager
from pymilvus import connections, Collection

print("Step 1: Connecting to Milvus...")
connections.connect(host=CONFIG.milvus_host, port=CONFIG.milvus_port)
col = Collection(CONFIG.milvus_collection)
col.load()

# Query existing DEMO_1 keyframes from Milvus
existing_entities = col.query(
    expr="video_id == 'DEMO_1'",
    output_fields=["id", "keyframe_id", "timestamp_ms", "frame_idx", "image_path", "visual_vector", "ocr_text"],
    limit=200
)
print(f"Loaded {len(existing_entities)} existing entities from Milvus for DEMO_1.")

# Step 2: Transcribe DEMO_1 with English ChunkFormer
print("Step 2: Transcribing DEMO_1.wav with English ChunkFormer...")
audio_path = CONFIG.audio_dir / "DEMO_1.wav"
asr = ChunkFormerASR(CONFIG)
asr_segments = asr.transcribe(audio_path, lang="en")
print(f"Transcribed {len(asr_segments)} English segments.")
for s in asr_segments:
    print(f"  [{s['start_ms']/1000:.1f}s - {s['end_ms']/1000:.1f}s]: {s['text_raw'][:80]}...")

# Step 3: Map English ASR to keyframes
existing_entities.sort(key=lambda x: x["timestamp_ms"])
frame_asr_map = {e["keyframe_id"]: [] for e in existing_entities}
for seg in asr_segments:
    s_ms = seg["start_ms"]
    e_ms = seg["end_ms"]
    txt = seg["text_raw"]
    for e in existing_entities:
        t_ms = e["timestamp_ms"]
        if s_ms <= t_ms <= e_ms:
            frame_asr_map[e["keyframe_id"]].append(txt)

# Step 4: Rebuild Milvus entities with normalized OCR and English ASR
updated_entities = []
for e in existing_entities:
    raw_ocr = str(e.get("ocr_text") or "").split("\n---NORMALIZED---\n")[0].strip()
    raw_asr = " ".join(frame_asr_map.get(e["keyframe_id"], [])).strip()

    ocr_stored = raw_ocr
    if raw_ocr:
        ocr_stored = f"{raw_ocr}\n---NORMALIZED---\n{raw_ocr.lower()}"

    asr_stored = raw_asr
    if raw_asr:
        asr_stored = f"{raw_asr}\n---NORMALIZED---\n{raw_asr.lower()}"

    updated_entities.append({
        "video_id": "DEMO_1",
        "keyframe_id": e["keyframe_id"],
        "timestamp_ms": int(e["timestamp_ms"]),
        "frame_idx": int(e["frame_idx"]),
        "image_path": e["image_path"],
        "visual_vector": e["visual_vector"],
        "ocr_text": ocr_stored[:8000],
        "asr_text": asr_stored[:8000],
    })

# Step 5: Replace in Milvus
print("Step 5: Updating Milvus collection...")
col.delete("video_id == 'DEMO_1'")
mgr = MilvusManager(CONFIG)
inserted = mgr.insert_batch(updated_entities)
print(f"Successfully re-inserted {inserted} moments for DEMO_1 into Milvus!")

# Step 6: Populate asr_segments SQLite database
print("Step 6: Updating asr.sqlite...")
asr_db = CONFIG.group_l_artifacts_dir / "asr.sqlite.bak_groupL_only"
if asr_db.exists():
    with sqlite3.connect(str(asr_db)) as conn:
        conn.execute("DELETE FROM asr_segments WHERE video_id = 'DEMO_1'")
        cur = conn.cursor()
        cur.execute("SELECT MAX(segment_rowid) FROM asr_segments")
        r_max = cur.fetchone()
        start_rowid = (r_max[0] if r_max and r_max[0] is not None else 0)

        rows = []
        for idx, seg in enumerate(asr_segments):
            s_ms = int(seg["start_ms"])
            e_ms = int(seg["end_ms"])
            raw_t = seg["text_raw"]
            norm_t = seg.get("text_normalized") or raw_t
            best_kf = min(existing_entities, key=lambda k: abs(k["timestamp_ms"] - s_ms)) if existing_entities else {}
            kid = best_kf.get("keyframe_id", f"DEMO_1_{idx:04d}")
            img_f = Path(best_kf.get("image_path", "")).name if best_kf else ""
            rows.append((
                "DEMO_1", idx, s_ms, e_ms, raw_t, norm_t,
                start_rowid + idx + 1, kid, 1, s_ms, img_f, 0
            ))
        cur.executemany(
            """
            INSERT INTO asr_segments (
                video_id, segment_id, start_ms, end_ms, text_raw, text_normalized,
                row_id, keyframe_id, shot_id, timestamp_ms, image_file, overlap_ms
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows
        )
        conn.commit()
    print(f"Inserted {len(rows)} segments into asr_segments SQLite.")

print("All steps completed successfully!")
