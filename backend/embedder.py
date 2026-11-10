from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import List, Union
import numpy as np
from PIL import Image
import torch
import torch.nn.functional as F
from torchvision import transforms
from torchvision.transforms import InterpolationMode
from transformers import AutoModel, AutoTokenizer

from .config import CONFIG, AppConfig

logger = logging.getLogger("MetaClipEmbedder")


def l2_normalize(array: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(array, axis=-1, keepdims=True)
    return array / np.clip(norms, 1e-12, None)


class MetaClipEmbedder:
    """Encodes text queries and video keyframes using MetaCLIP-2 (ViT-B/16-384)."""

    def __init__(self, config: AppConfig = CONFIG):
        self.config = config
        self.device = torch.device(config.device)
        self.dtype = torch.float16 if config.gpu_dtype == "float16" and config.device.startswith("cuda") else torch.float32

        logger.info("Loading MetaCLIP-2 text tokenizer: %s", config.metaclip_model_id)
        # AutoTokenizer selects XLMRoberta correctly for MetaCLIP-2
        self.tokenizer = AutoTokenizer.from_pretrained(
            config.metaclip_model_id,
            trust_remote_code=True,
        )

        logger.info("Loading MetaCLIP-2 model on %s (%s) ...", self.device, self.dtype)
        self.model = AutoModel.from_pretrained(
            config.metaclip_model_id,
            torch_dtype=self.dtype,
            trust_remote_code=True,
        ).to(self.device)
        self.model.eval()

        # Standard MetaCLIP-2 / CLIP vision preprocessing (384x384, bicubic, CLIP mean & std)
        self.preprocess = transforms.Compose([
            transforms.Resize((config.metaclip_image_size, config.metaclip_image_size), interpolation=InterpolationMode.BICUBIC),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=(0.48145466, 0.4578275, 0.40821073),
                std=(0.26862954, 0.26130258, 0.27577711),
            ),
        ])
        logger.info("MetaCLIP-2 Embedder ready.")

    def encode_text(self, text: str) -> np.ndarray:
        """Encodes a single text query into a 512-dim normalized vector."""
        if not text or not text.strip():
            return np.zeros((self.config.embedding_dim,), dtype=np.float32)

        # The tokenizer may not know the text tower's limit (77 for CLIP-style models), so pass it
        # explicitly; otherwise a long query crashes the model instead of being truncated.
        text_cfg = getattr(getattr(self.model, "config", None), "text_config", None)
        max_len = int(getattr(text_cfg, "max_position_embeddings", 0) or 77)
        inputs = self.tokenizer(text=[text.strip()], padding=True, truncation=True, max_length=max_len, return_tensors="pt")
        inputs = {k: v.to(self.device) for k, v in inputs.items()}

        with torch.inference_mode():
            if hasattr(self.model, "get_text_features"):
                emb = self.model.get_text_features(**inputs)
            else:
                out = self.model(**inputs)
                emb = getattr(out, "text_embeds", out[0])

            if hasattr(emb, "pooler_output") and emb.pooler_output is not None:
                emb = emb.pooler_output
            elif isinstance(emb, (tuple, list)):
                emb = emb[0]

            emb = F.normalize(emb, p=2, dim=-1)
            vec = emb.float().cpu().numpy()[0]
            return l2_normalize(vec)

    def encode_frames(self, images: List[Union[str, Path, Image.Image]], batch_size: int = 32) -> np.ndarray:
        """Batch encodes keyframe images into normalized 512-dim vectors."""
        if not images:
            return np.empty((0, self.config.embedding_dim), dtype=np.float32)

        all_tensors = []
        for item in images:
            if isinstance(item, (str, Path)):
                with Image.open(item) as img:
                    tensor = self.preprocess(img.convert("RGB"))
            elif isinstance(item, Image.Image):
                tensor = self.preprocess(item.convert("RGB"))
            else:
                raise TypeError(f"Unsupported image type: {type(item)}")
            all_tensors.append(tensor)

        all_embeddings = []
        with torch.inference_mode():
            for i in range(0, len(all_tensors), batch_size):
                batch = torch.stack(all_tensors[i:i + batch_size]).to(self.device, dtype=self.dtype)
                if hasattr(self.model, "get_image_features"):
                    image_embeds = self.model.get_image_features(pixel_values=batch)
                else:
                    out = self.model(pixel_values=batch)
                    image_embeds = getattr(out, "image_embeds", out[0])

                if hasattr(image_embeds, "pooler_output") and image_embeds.pooler_output is not None:
                    image_embeds = image_embeds.pooler_output
                elif isinstance(image_embeds, (tuple, list)):
                    image_embeds = image_embeds[0]

                emb = F.normalize(image_embeds, p=2, dim=-1)
                all_embeddings.append(emb.float().cpu().numpy())

        res = np.concatenate(all_embeddings, axis=0) if all_embeddings else np.empty((0, self.config.embedding_dim), dtype=np.float32)
        return l2_normalize(res)
