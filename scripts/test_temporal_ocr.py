import time, sys
from pathlib import Path
from PIL import Image
import numpy as np
import cv2

sys.path.insert(0, '.')
from backend.config import CONFIG
from backend.ocr_engine import PPOCREngine

demo_dir = Path('storage/keyframes/DEMO_1')
imgs = sorted(list(demo_dir.glob('*.jpg')))
print(f"Total frames: {len(imgs)}")

# Let's compute fast visual features (64x64 L2-normalized) for all 453 frames
t0 = time.time()
features = []
for p in imgs:
    bgr = cv2.imread(str(p))
    small = cv2.resize(bgr, (64, 64), interpolation=cv2.INTER_LINEAR).astype(np.float32).reshape(-1)
    norm = np.linalg.norm(small)
    if norm > 1e-12: small /= norm
    features.append(small)
t_feat = time.time() - t0
print(f"Computed features for all 453 frames in: {t_feat:.2f}s ({t_feat/len(imgs)*1000:.2f}ms/frame)")

# If cosine similarity between consecutive frames is >= threshold, they share the same scene text!
for thresh in [0.92, 0.94, 0.95, 0.96]:
    groups = []
    current_anchor = 0
    anchor_indices = [0]
    
    for i in range(1, len(features)):
        sim = float(np.dot(features[i], features[current_anchor]))
        # Also check consecutive similarity
        consec_sim = float(np.dot(features[i], features[i-1]))
        if consec_sim < thresh:
            # Visual scene text changed -> need fresh OCR!
            current_anchor = i
            anchor_indices.append(i)
        else:
            # Same visual state -> can reuse anchor OCR!
            pass
            
    print(f"Threshold {thresh:.2f}: Need OCR on {len(anchor_indices)}/{len(imgs)} frames ({len(anchor_indices)/len(imgs)*100:.1f}%) | Speedup: {len(imgs)/len(anchor_indices):.2f}x!")
