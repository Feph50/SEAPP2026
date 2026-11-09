from __future__ import annotations

import logging
from pathlib import Path
import re
from typing import Any, List, Sequence, Union
import unicodedata
import cv2
import numpy as np
from PIL import Image
import torch
from transformers import (
    AutoImageProcessor,
    AutoModelForObjectDetection,
    AutoModelForTextRecognition,
)

from .config import CONFIG, AppConfig

logger = logging.getLogger("PPOCREngine")


def normalize_ocr_text(value: str) -> str:
    """Normalizes Unicode text to NFC and lowercases it."""
    return " ".join(unicodedata.normalize("NFC", str(value)).casefold().split())


def fold_ocr_text(value: str) -> str:
    """Removes Vietnamese accents for accent-insensitive search."""
    normalized = unicodedata.normalize("NFD", normalize_ocr_text(value))
    stripped = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    return stripped.replace("đ", "d").replace("Đ", "D")


def order_quad(points: np.ndarray) -> np.ndarray:
    points = np.asarray(points, dtype=np.float32).reshape(-1, 2)
    if len(points) != 4:
        rect = cv2.minAreaRect(points)
        points = cv2.boxPoints(rect).astype(np.float32)

    sums = points.sum(axis=1)
    diffs = np.diff(points, axis=1).reshape(-1)

    ordered = np.zeros((4, 2), dtype=np.float32)
    ordered[0] = points[np.argmin(sums)]
    ordered[2] = points[np.argmax(sums)]
    ordered[1] = points[np.argmin(diffs)]
    ordered[3] = points[np.argmax(diffs)]
    return ordered


def polygon_to_crop(rgb_or_image: Union[np.ndarray, Image.Image], polygon: Sequence[Sequence[float]]) -> Optional[Image.Image]:
    quad = order_quad(np.asarray(polygon, dtype=np.float32))
    top_left, top_right, bottom_right, bottom_left = quad

    width_top = np.linalg.norm(top_right - top_left)
    width_bottom = np.linalg.norm(bottom_right - bottom_left)
    height_left = np.linalg.norm(bottom_left - top_left)
    height_right = np.linalg.norm(bottom_right - top_right)

    width = max(1, int(round(max(width_top, width_bottom))))
    height = max(1, int(round(max(height_left, height_right))))

    if width < 4 or height < 4:
        return None

    destination = np.asarray(
        [
            [0, 0],
            [width - 1, 0],
            [width - 1, height - 1],
            [0, height - 1],
        ],
        dtype=np.float32,
    )
    matrix = cv2.getPerspectiveTransform(quad, destination)
    rgb = rgb_or_image if isinstance(rgb_or_image, np.ndarray) else np.asarray(rgb_or_image.convert("RGB"))
    warped = cv2.warpPerspective(rgb, matrix, (width, height), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    # Vertical text rotated to horizontal
    if height > width * 1.5:
        warped = np.rot90(warped, k=1).copy()
    return Image.fromarray(warped)



class PPOCREngine:
    """Detects and recognizes scene text on video keyframes using PP-OCRv6 Safetensors with high throughput."""

    def __init__(self, config: AppConfig = CONFIG):
        self.config = config
        self.device = torch.device(config.device)
        self.dtype = torch.float16 if config.gpu_dtype == "float16" and str(config.device).startswith("cuda") else torch.float32

        if self.device.type == "cuda":
            torch.backends.cudnn.benchmark = True

        logger.info("Loading PP-OCRv6 detector: %s (%s)", config.ocr_det_model_id, self.dtype)
        self.det_processor = AutoImageProcessor.from_pretrained(config.ocr_det_model_id)
        self.detector = AutoModelForObjectDetection.from_pretrained(
            config.ocr_det_model_id,
            dtype=self.dtype,
        ).to(self.device).eval()

        logger.info("Loading PP-OCRv6 recognizer: %s (%s)", config.ocr_rec_model_id, self.dtype)
        self.rec_processor = AutoImageProcessor.from_pretrained(config.ocr_rec_model_id)
        self.recognizer = AutoModelForTextRecognition.from_pretrained(
            config.ocr_rec_model_id,
            dtype=self.dtype,
        ).to(self.device).eval()

        logger.info("PP-OCRv6 Engine initialized on %s with %s (cudnn.benchmark=True).", self.device, self.dtype)

    def _result_to_regions(self, result: dict[str, Any]) -> List[dict[str, Any]]:
        raw_boxes = result.get("polygons") if "polygons" in result else result.get("boxes", [])
        raw_scores = result.get("scores", [])

        if hasattr(raw_boxes, "detach"):
            raw_boxes = raw_boxes.detach().cpu().float().numpy()
        else:
            raw_boxes = np.asarray(raw_boxes)

        if hasattr(raw_scores, "detach"):
            raw_scores = raw_scores.detach().cpu().float().numpy()
        else:
            raw_scores = np.asarray(raw_scores)

        regions = []
        for idx, raw_box in enumerate(raw_boxes):
            box = np.asarray(raw_box, dtype=np.float32)
            if box.ndim == 1 and box.size == 4:
                x1, y1, x2, y2 = box.tolist()
                polygon = [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]
            elif box.ndim == 1 and box.size >= 8:
                polygon = box[:8].reshape(4, 2).tolist()
            else:
                polygon = order_quad(box.reshape(-1, 2)).tolist()

            score = float(raw_scores[idx]) if idx < len(raw_scores) else 1.0
            regions.append({"polygon": polygon, "detection_score": score})
        return regions

    def _detect_batch(self, batch_imgs: List[Image.Image], limit_side_len: int) -> List[dict[str, Any]]:
        """Runs the text detector on a batch and returns one post-processed detection dict per image."""
        inputs = self.det_processor(
            images=batch_imgs,
            return_tensors="pt",
            limit_type="max",
            limit_side_len=limit_side_len,
        )
        target_sizes = inputs.get("target_sizes")
        model_inputs = {
            k: v.to(self.device, dtype=self.dtype) if torch.is_floating_point(v) else v.to(self.device)
            for k, v in inputs.items()
            if k != "target_sizes"
        }
        try:
            with torch.inference_mode():
                outputs = self.detector(**model_inputs)
            return self.det_processor.post_process_object_detection(
                outputs,
                target_sizes=target_sizes,
                threshold=0.20,
                box_threshold=0.45,
                max_candidates=1000,
                unclip_ratio=1.40,
            )
        finally:
            del model_inputs, inputs

    def process_frames(self, image_inputs: List[Union[str, Path, Image.Image]]) -> List[str]:
        """Runs detection and text recognition on a list of frames, returning full frame OCR text with optimal batching."""
        if not image_inputs:
            return []

        images: List[Image.Image] = []
        images_np: List[np.ndarray] = []
        for item in image_inputs:
            if isinstance(item, (str, Path)):
                pil_img = Image.open(item).convert("RGB")
            elif isinstance(item, Image.Image):
                pil_img = item.convert("RGB")
            else:
                raise TypeError(f"Unsupported image input type: {type(item)}")
            images.append(pil_img)
            images_np.append(np.asarray(pil_img))

        # Step 1: Detect text regions in mini-batches (4 frames per batch on 4GB GPUs)
        det_batch_size = max(1, getattr(self.config, "ocr_det_batch_size", 4))
        limit_side_len = getattr(self.config, "ocr_limit_side_len", 720)
        all_crops: List[Image.Image] = []
        crop_to_frame_map: List[int] = []

        for b_start in range(0, len(images), det_batch_size):
            batch_imgs = images[b_start:b_start + det_batch_size]
            batch_np = images_np[b_start:b_start + det_batch_size]

            try:
                detections = self._detect_batch(batch_imgs, limit_side_len)
            except (torch.cuda.OutOfMemoryError, RuntimeError) as exc:
                if "out of memory" not in str(exc).lower():
                    raise
                logger.warning("CUDA OOM in PP-OCRv6 detector batch. Clearing cache and retrying frame by frame at 640px...")
                if self.device.type == "cuda":
                    torch.cuda.empty_cache()
                # Each frame is post-processed with its own target size, so boxes map back to the original image.
                detections = []
                for single_img in batch_imgs:
                    detections.extend(self._detect_batch([single_img], 640))

            for local_idx, (rgb_arr, det) in enumerate(zip(batch_np, detections)):
                frame_idx = b_start + local_idx
                regions = self._result_to_regions(det)
                for r in regions:
                    crop = polygon_to_crop(rgb_arr, r["polygon"])
                    if crop is not None:
                        all_crops.append(crop)
                        crop_to_frame_map.append(frame_idx)

            del detections

        # Step 2: Recognize text on all cropped regions in optimized mini-batches (32 crops per batch)
        rec_batch_size = max(1, getattr(self.config, "ocr_rec_batch_size", 32))
        recognized_texts_by_frame: List[List[str]] = [[] for _ in range(len(images))]
        if all_crops:
            for start in range(0, len(all_crops), rec_batch_size):
                batch_crops = all_crops[start:start + rec_batch_size]
                rec_inputs = self.rec_processor(images=batch_crops, return_tensors="pt")
                rec_model_inputs = {
                    k: v.to(self.device, dtype=self.dtype) if torch.is_floating_point(v) else v.to(self.device)
                    for k, v in rec_inputs.items()
                }
                with torch.inference_mode():
                    rec_outputs = self.recognizer(**rec_model_inputs)

                decoded = self.rec_processor.post_process_text_recognition(rec_outputs)
                for crop_offset, item in enumerate(decoded):
                    text = str(item.get("text", "")).strip()
                    score = float(item.get("score", 0.0))
                    if text and score >= 0.35:
                        global_crop_idx = start + crop_offset
                        target_frame = crop_to_frame_map[global_crop_idx]
                        recognized_texts_by_frame[target_frame].append(text)

                del rec_model_inputs, rec_outputs, rec_inputs

        # Final memory cleanup once after all batches complete
        if self.device.type == "cuda":
            torch.cuda.empty_cache()

        # Step 3: Concatenate into frame text
        results = [" ".join(texts) for texts in recognized_texts_by_frame]
        return results
