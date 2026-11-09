import time, sys
from pathlib import Path
from PIL import Image
import torch
import numpy as np
import cv2

sys.path.insert(0, '.')
from backend.config import CONFIG
from backend.ocr_engine import PPOCREngine, order_quad

demo_dir = Path('storage/keyframes/DEMO_1')
imgs = sorted(list(demo_dir.glob('*.jpg')))[:50]
print(f"Comparing on {len(imgs)} frames from DEMO_1...")

engine = PPOCREngine(CONFIG)

# 1. Run Baseline
t0 = time.time()
baseline_texts = engine.process_frames(imgs)
t_base = time.time() - t0
print(f"1. Baseline: {t_base:.2f}s ({t_base/len(imgs):.3f}s/frame, {len(imgs)/t_base:.1f} fps)")

# 2. Optimized process_frames function
def fast_polygon_to_crop(rgb_np: np.ndarray, polygon: list) -> Image.Image:
    quad = order_quad(np.asarray(polygon, dtype=np.float32))
    top_left, top_right, bottom_right, bottom_left = quad

    width_top = np.linalg.norm(top_right - top_left)
    width_bottom = np.linalg.norm(bottom_right - bottom_left)
    height_left = np.linalg.norm(bottom_left - top_left)
    height_right = np.linalg.norm(bottom_right - top_right)

    width = max(1, int(round(max(width_top, width_bottom))))
    height = max(1, int(round(max(height_left, height_right))))

    destination = np.asarray(
        [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]],
        dtype=np.float32,
    )
    matrix = cv2.getPerspectiveTransform(quad, destination)
    warped = cv2.warpPerspective(rgb_np, matrix, (width, height), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    if height > width * 1.5:
        warped = np.rot90(warped, k=1).copy()
    return Image.fromarray(warped)

def optimized_process_frames(engine: PPOCREngine, image_inputs, det_batch_size=4, rec_batch_size=32, limit_side_len=720):
    if not image_inputs:
        return []

    images = []
    images_np = []
    for item in image_inputs:
        if isinstance(item, (str, Path)):
            pil_img = Image.open(item).convert("RGB")
        else:
            pil_img = item.convert("RGB")
        images.append(pil_img)
        images_np.append(np.asarray(pil_img))

    all_crops = []
    crop_to_frame_map = []

    # Step 1: Detect in batches of det_batch_size (e.g. 4)
    for b_start in range(0, len(images), det_batch_size):
        batch_imgs = images[b_start:b_start + det_batch_size]
        batch_np = images_np[b_start:b_start + det_batch_size]

        inputs = engine.det_processor(
            images=batch_imgs,
            return_tensors="pt",
            limit_type="max",
            limit_side_len=limit_side_len,
        )
        target_sizes = inputs.get("target_sizes")
        model_inputs = {
            k: v.to(engine.device, dtype=engine.dtype) if torch.is_floating_point(v) else v.to(engine.device)
            for k, v in inputs.items()
            if k != "target_sizes"
        }

        with torch.inference_mode():
            outputs = engine.detector(**model_inputs)

        detections = engine.det_processor.post_process_object_detection(
            outputs,
            target_sizes=target_sizes,
            threshold=0.20,
            box_threshold=0.45,
            max_candidates=1000,
            unclip_ratio=1.40,
        )

        for local_idx, (rgb_arr, det) in enumerate(zip(batch_np, detections)):
            frame_idx = b_start + local_idx
            regions = engine._result_to_regions(det)
            for r in regions:
                crop = fast_polygon_to_crop(rgb_arr, r["polygon"])
                if crop.width >= 4 and crop.height >= 4:
                    all_crops.append(crop)
                    crop_to_frame_map.append(frame_idx)

    # Step 2: Recognize in larger batches (e.g. 32)
    recognized_texts_by_frame = [[] for _ in range(len(images))]
    if all_crops:
        for start in range(0, len(all_crops), rec_batch_size):
            batch_crops = all_crops[start:start + rec_batch_size]
            rec_inputs = engine.rec_processor(images=batch_crops, return_tensors="pt")
            rec_model_inputs = {
                k: v.to(engine.device, dtype=engine.dtype) if torch.is_floating_point(v) else v.to(engine.device)
                for k, v in rec_inputs.items()
            }
            with torch.inference_mode():
                rec_outputs = engine.recognizer(**rec_model_inputs)

            decoded = engine.rec_processor.post_process_text_recognition(rec_outputs)
            for crop_offset, item in enumerate(decoded):
                text = str(item.get("text", "")).strip()
                score = float(item.get("score", 0.0))
                if text and score >= 0.35:
                    global_crop_idx = start + crop_offset
                    target_frame = crop_to_frame_map[global_crop_idx]
                    recognized_texts_by_frame[target_frame].append(text)

    # Free cache once at the very end
    if engine.device.type == "cuda":
        torch.cuda.empty_cache()

    return [" ".join(texts) for texts in recognized_texts_by_frame]

# Measure Optimized
t0 = time.time()
opt_texts = optimized_process_frames(engine, imgs, det_batch_size=4, rec_batch_size=32, limit_side_len=720)
t_opt = time.time() - t0
print(f"2. Optimized: {t_opt:.2f}s ({t_opt/len(imgs):.3f}s/frame, {len(imgs)/t_opt:.1f} fps) -> {t_base/t_opt:.2f}x FASTER!")

# Compare Text Accuracy Word-for-Word
print("\n--- TEXT COMPARISON SAMPLE ---")
matches = 0
for i in range(len(imgs)):
    b_t = baseline_texts[i].strip()
    o_t = opt_texts[i].strip()
    if b_t or o_t:
        print(f"Frame {i:2d} | BASE: '{b_t}' | OPT: '{o_t}'")
        if b_t == o_t:
            matches += 1
print(f"Identical text matches: {matches} frames")
