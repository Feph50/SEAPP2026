import time, os, sys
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
print(f"Testing on {len(imgs)} frames from DEMO_1...")

# Baseline engine
engine = PPOCREngine(CONFIG)

# Warmup
_ = engine.process_frames(imgs[:2])

# Measure Baseline on 50 frames
t0 = time.time()
baseline_results = engine.process_frames(imgs)
t_base = time.time() - t0
print(f"Baseline on {len(imgs)} frames: {t_base:.2f}s ({t_base/len(imgs):.3f}s/frame, {len(imgs)/t_base:.1f} fps)")

# Check how many characters / non-empty texts were found
base_text_count = sum(len(r.strip()) > 0 for r in baseline_results)
print(f"Baseline non-empty frames: {base_text_count}/{len(imgs)}")
sample_texts = [(i, r) for i, r in enumerate(baseline_results) if r.strip()][:5]
for i, t in sample_texts:
    print(f"  Frame {i}: {t}")
