"""
Multilingual sentence embeddings for meaning-based search over spoken (ASR) and on-screen (OCR)
text, e.g. "xe cộ va chạm" finds a segment that says "tai nạn giao thông".

Default model: intfloat/multilingual-e5-base (768-dim). E5 expects "query: " / "passage: " prefixes.
"""

from __future__ import annotations

import logging
import threading
from typing import List, Sequence

import numpy as np
import torch
import torch.nn.functional as F

from .config import CONFIG, AppConfig

logger = logging.getLogger("TextEmbedder")


class TextEmbedder:
    def __init__(self, config: AppConfig = CONFIG):
        from transformers import AutoModel, AutoTokenizer

        self.config = config
        self.model_id = config.text_model_id
        self.device = torch.device(config.device)
        self.dtype = torch.float16 if self.device.type == "cuda" else torch.float32
        self.max_length = int(getattr(config, "text_max_tokens", 128))
        self._lock = threading.Lock()  # shared by search requests and ingestion threads

        logger.info("Loading text embedding model %s (%s) ...", self.model_id, self.dtype)
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_id)
        self.model = AutoModel.from_pretrained(self.model_id, dtype=self.dtype).to(self.device).eval()
        self.dim = int(self.model.config.hidden_size)
        logger.info("Text embedding model ready (dim=%d) on %s.", self.dim, self.device)

    def _encode(self, texts: Sequence[str], prefix: str, batch_size: int) -> np.ndarray:
        if not texts:
            return np.empty((0, self.dim), dtype=np.float32)
        out: List[np.ndarray] = []
        with self._lock:
            for start in range(0, len(texts), batch_size):
                chunk = [f"{prefix}{t}" for t in texts[start:start + batch_size]]
                batch = self.tokenizer(
                    chunk, padding=True, truncation=True, max_length=self.max_length, return_tensors="pt"
                ).to(self.device)
                with torch.inference_mode():
                    hidden = self.model(**batch).last_hidden_state
                mask = batch["attention_mask"].unsqueeze(-1).to(hidden.dtype)
                pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-6)
                out.append(F.normalize(pooled.float(), p=2, dim=-1).cpu().numpy())
        return np.concatenate(out, axis=0).astype(np.float32)

    def encode_query(self, text: str) -> np.ndarray:
        return self._encode([text.strip()], "query: ", 1)[0]

    def encode_passages(self, texts: Sequence[str], batch_size: int = 64) -> np.ndarray:
        return self._encode([t.strip() for t in texts], "passage: ", batch_size)
