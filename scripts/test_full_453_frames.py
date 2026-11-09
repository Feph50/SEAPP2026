import sys, time, torch
from transformers import AutoImageProcessor, AutoModelForObjectDetection, AutoModelForTextRecognition
from PIL import Image
import numpy as np
import cv2
from pathlib import Path

sys.path.insert(0, '.')
from backend.config import CONFIG
from backend.ocr_engine import order_quad

device = 'cuda'
dtype = torch.float16

det_id = CONFIG.ocr_det_model_id
rec_id = CONFIG.ocr_rec_model_id

print(f"Loading models: {det_id} and {rec_id} on {device} ({dtype})...")
t0 = time.time()
det_proc = AutoImageProcessor.from_pretrained(det_id)
det_model = AutoModelForObjectDetection.from_pretrained(det_id, dtype=dtype).to(device).eval()

rec_proc = AutoImageProcessor.from_pretrained(rec_id)
rec_model = AutoModelForTextRecognition.from_pretrained(rec_id, dtype=dtype).to(device).eval()
print(f"Models loaded in {time.time()-t0:.2f}s")

demo_dir = Path('storage/keyframes/DEMO_1')
imgs = sorted(list(demo_dir.glob('*.jpg')))
print(f"Running FULL OCR on all {len(imgs)} frames of DEMO_1...")

# Warmup
with torch.inference_mode():
    dummy = torch.zeros(1, 3, 416, 704, device=device, dtype=dtype)
    _ = det_model(pixel_values=dummy)
    dummy_crop = torch.zeros(1, 3, 48, 320, device=device, dtype=dtype)
    _ = rec_model(pixel_values=dummy_crop)
torch.cuda.synchronize()

t_start = time.time()

# 1. Fast image loading
loaded_imgs = [Image.open(p).convert('RGB') for p in imgs]
np_imgs = [np.asarray(im) for im in loaded_imgs]
t_load = time.time() - t_start
print(f"1. Image loading: {t_load:.2f}s")

det_batch_size = 4
limit_side_len = 720
all_crops = []
crop_map = []

t_det_start = time.time()
for b in range(0, len(loaded_imgs), det_batch_size):
    b_imgs = loaded_imgs[b:b+det_batch_size]
    b_np = np_imgs[b:b+det_batch_size]

    inp = det_proc(images=b_imgs, return_tensors='pt', limit_type='max', limit_side_len=limit_side_len)
    m_in = {k: v.to(device, dtype=dtype) if torch.is_floating_point(v) else v.to(device) for k, v in inp.items() if k != 'target_sizes'}
    with torch.inference_mode():
        out = det_model(**m_in)
    dets = det_proc.post_process_object_detection(out, target_sizes=inp.get('target_sizes'), threshold=0.20, box_threshold=0.45)

    for l_idx, (rgb_arr, d) in enumerate(zip(b_np, dets)):
        f_idx = b + l_idx
        boxes = d.get('polygons', d.get('boxes', []))
        for raw_b in boxes:
            if hasattr(raw_b, 'detach'):
                box = raw_b.detach().cpu().numpy().astype(np.float32)
            else:
                box = np.asarray(raw_b, dtype=np.float32)
            if box.ndim == 1 and box.size == 4:
                x1, y1, x2, y2 = box.tolist()
                poly = [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]
            else:
                poly = order_quad(box.reshape(-1, 2)).tolist()
            quad = order_quad(np.asarray(poly, dtype=np.float32))
            top_l, top_r, bot_r, bot_l = quad
            w = max(1, int(round(max(np.linalg.norm(top_r - top_l), np.linalg.norm(bot_r - bot_l)))))
            h = max(1, int(round(max(np.linalg.norm(bot_l - top_l), np.linalg.norm(bot_r - top_r)))))
            dest = np.asarray([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float32)
            M = cv2.getPerspectiveTransform(quad, dest)
            warped = cv2.warpPerspective(rgb_arr, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            if h > w * 1.5: warped = np.rot90(warped, k=1).copy()
            if w >= 4 and h >= 4:
                all_crops.append(Image.fromarray(warped))
                crop_map.append(f_idx)

t_det = time.time() - t_det_start
print(f"2. Detection on {len(imgs)} frames: {t_det:.2f}s ({len(imgs)/t_det:.1f} FPS), total text boxes found: {len(all_crops)}")

# Step 2: Recognition in batches of 32
rec_batch_size = 32
t_rec_start = time.time()
frame_texts = [[] for _ in range(len(imgs))]

if all_crops:
    for s in range(0, len(all_crops), rec_batch_size):
        b_c = all_crops[s:s+rec_batch_size]
        rec_inp = rec_proc(images=b_c, return_tensors='pt')
        m_rec_in = {k: v.to(device, dtype=dtype) if torch.is_floating_point(v) else v.to(device) for k, v in rec_inp.items()}
        with torch.inference_mode():
            rec_out = rec_model(**m_rec_in)
        dec = rec_proc.post_process_text_recognition(rec_out)
        for offset, item in enumerate(dec):
            txt = str(item.get('text', '')).strip()
            score = float(item.get('score', 0.0))
            if txt and score >= 0.35:
                frame_texts[crop_map[s + offset]].append(txt)

t_rec = time.time() - t_rec_start
print(f"3. Recognition on {len(all_crops)} text crops: {t_rec:.2f}s ({len(all_crops)/max(1e-4, t_rec):.1f} crops/s)")

total_time = time.time() - t_start
print(f"\n==================================================================")
print(f"=== FULL OCR ON ALL {len(imgs)} FRAMES COMPLETED IN: {total_time:.2f}s ({total_time/len(imgs)*1000:.1f}ms/frame, {len(imgs)/total_time:.1f} FPS) ===")
print(f"=== Extrapolated: OLD took ~174s (> 2.9 mins) -> NEW takes {total_time:.1f}s ({174.0/total_time:.2f}x FASTER!) ===")
print(f"==================================================================")

# Count non-empty texts
non_empty = sum(len(t) > 0 for t in frame_texts)
print(f"Frames with detected text: {non_empty}/{len(imgs)}")
for i in [6, 7, 8, 11, 12, 13, 14, 15, 16, 17, 19, 20]:
    if i < len(frame_texts):
        line = " ".join(frame_texts[i])
        print(f"Frame {i:3d}: {line}")
