import time
from pathlib import Path
from PIL import Image
import torch
import numpy as np

from backend.config import CONFIG
from backend.ocr_engine import PPOCREngine, polygon_to_crop

demo_dir = Path('storage/keyframes/DEMO_1')
imgs = sorted(list(demo_dir.glob('*.jpg')))[:20]

engine = PPOCREngine(CONFIG)

# Detailed timing breakdown
times = {
    "load_images": 0.0,
    "det_preprocess": 0.0,
    "det_gpu_forward": 0.0,
    "det_postprocess": 0.0,
    "crops_extract": 0.0,
    "rec_preprocess": 0.0,
    "rec_gpu_forward": 0.0,
    "rec_postprocess": 0.0,
    "empty_cache": 0.0,
}

t_start = time.time()

# 1. Load images
t0 = time.time()
loaded_imgs = [Image.open(p).convert("RGB") for p in imgs]
times["load_images"] = time.time() - t0

# 2. Detection in batches of 2
det_batch_size = 2
all_crops = []
crop_to_frame = []

for b in range(0, len(loaded_imgs), det_batch_size):
    batch = loaded_imgs[b:b+det_batch_size]

    t0 = time.time()
    inputs = engine.det_processor(images=batch, return_tensors="pt", limit_type="max", limit_side_len=960)
    target_sizes = inputs.get("target_sizes")
    model_inputs = {
        k: v.to(engine.device, dtype=engine.dtype) if torch.is_floating_point(v) else v.to(engine.device)
        for k, v in inputs.items() if k != "target_sizes"
    }
    times["det_preprocess"] += time.time() - t0

    t0 = time.time()
    with torch.inference_mode():
        outputs = engine.detector(**model_inputs)
    torch.cuda.synchronize()
    times["det_gpu_forward"] += time.time() - t0

    t0 = time.time()
    detections = engine.det_processor.post_process_object_detection(
        outputs,
        target_sizes=target_sizes,
        threshold=0.20,
        box_threshold=0.45,
        max_candidates=1000,
        unclip_ratio=1.40,
    )
    times["det_postprocess"] += time.time() - t0

    t0 = time.time()
    for local_idx, (img, det) in enumerate(zip(batch, detections)):
        frame_idx = b + local_idx
        regions = engine._result_to_regions(det)
        for r in regions:
            crop = polygon_to_crop(img, r["polygon"])
            if crop.width >= 4 and crop.height >= 4:
                all_crops.append(crop)
                crop_to_frame.append(frame_idx)
    times["crops_extract"] += time.time() - t0

    t0 = time.time()
    del model_inputs, outputs, inputs
    torch.cuda.empty_cache()
    times["empty_cache"] += time.time() - t0

# 3. Recognition
rec_batch_size = 16
for s in range(0, len(all_crops), rec_batch_size):
    b_crops = all_crops[s:s+rec_batch_size]
    t0 = time.time()
    rec_inputs = engine.rec_processor(images=b_crops, return_tensors="pt")
    rec_model_inputs = {
        k: v.to(engine.device, dtype=engine.dtype) if torch.is_floating_point(v) else v.to(engine.device)
        for k, v in rec_inputs.items()
    }
    times["rec_preprocess"] += time.time() - t0

    t0 = time.time()
    with torch.inference_mode():
        rec_outputs = engine.recognizer(**rec_model_inputs)
    torch.cuda.synchronize()
    times["rec_gpu_forward"] += time.time() - t0

    t0 = time.time()
    decoded = engine.rec_processor.post_process_text_recognition(rec_outputs)
    times["rec_postprocess"] += time.time() - t0

    t0 = time.time()
    del rec_model_inputs, rec_outputs, rec_inputs
    torch.cuda.empty_cache()
    times["empty_cache"] += time.time() - t0

total_t = time.time() - t_start
print(f"Total time for 20 frames: {total_t:.3f}s")
print(f"Total crops detected: {len(all_crops)}")
print("\n--- TIMING BREAKDOWN ---")
for k, v in times.items():
    print(f"  {k:20s}: {v:.3f}s ({v/total_t*100:5.1f}%)")
