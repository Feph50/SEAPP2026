from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# Model weights (MetaCLIP-2, PP-OCRv6, ChunkFormer, E5, OmniShotCut) are cached inside the project
# (models/huggingface) instead of the user profile on drive C. This must run before huggingface_hub
# or transformers are imported. Set HF_HOME yourself to use another folder, and HF_HUB_OFFLINE=1 to
# forbid any download.
os.environ.setdefault("HF_HOME", str(Path(__file__).resolve().parent.parent / "models" / "huggingface"))

import torch


@dataclass
class AppConfig:
    # Project paths
    project_root: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent)
    storage_dir: Path = field(init=False)
    videos_dir: Path = field(init=False)
    keyframes_dir: Path = field(init=False)
    audio_dir: Path = field(init=False)
    frontend_dir: Path = field(init=False)
    artifacts_dir: Path = field(init=False)
    group_l_artifacts_dir: Path = field(init=False)
    hls_dir: Path = field(init=False)
    thumbs_dir: Path = field(init=False)

    # Milvus settings
    milvus_host: str = os.environ.get("MILVUS_HOST", "127.0.0.1")
    milvus_port: int = int(os.environ.get("MILVUS_PORT", "19530"))
    milvus_collection: str = "seapp_video_moments"
    milvus_index_type: str = "HNSW"  # or IVF_FLAT
    milvus_metric_type: str = "COSINE"  # or IP

    # MetaCLIP-2 settings
    metaclip_model_id: str = "facebook/metaclip-2-worldwide-b16-384"
    embedding_dim: int = 512
    metaclip_image_size: int = 384
    metaclip_batch_size: int = 32

    # PP-OCRv6 settings (Safetensors / Transformers)
    ocr_det_model_id: str = "PaddlePaddle/PP-OCRv6_medium_det_safetensors"
    ocr_rec_model_id: str = "PaddlePaddle/PP-OCRv6_medium_rec_safetensors"
    ocr_det_batch_size: int = 4
    ocr_rec_batch_size: int = 32
    # Keyframes this similar (MetaCLIP cosine) to the last OCR'd frame reuse its text; 1.0 disables.
    ocr_reuse_similarity: float = float(os.environ.get("SEAPP_OCR_REUSE_SIMILARITY", "0.97"))

    # ChunkFormer ASR settings
    asr_vi_model_id: str = "khanhld/chunkformer-ctc-large-vie"
    asr_en_model_id: str = "khanhld/chunkformer-large-en-libri-960h"
    default_asr_lang: str = "vi"
    # Meaning-based search over OCR/ASR text (multilingual sentence embeddings)
    text_model_id: str = os.environ.get("SEAPP_TEXT_MODEL", "intfloat/multilingual-e5-base")
    text_embedding_dim: int = int(os.environ.get("SEAPP_TEXT_DIM", "768"))
    text_collection: str = "seapp_text_units"
    # Cosine similarity below this is treated as unrelated (E5 scores sit around 0.75-0.90).
    text_min_similarity: float = float(os.environ.get("SEAPP_TEXT_MIN_SIM", "0.82"))
    semantic_text_enabled: bool = os.environ.get("SEAPP_SEMANTIC_TEXT", "1") != "0"

    # Run ASR alongside OCR: "auto" (only with >= 8 GB VRAM or on CPU), "1" or "0".
    asr_parallel: str = os.environ.get("SEAPP_ASR_PARALLEL", "auto")

    # Hardware & Performance
    device: str = "cuda" if torch.cuda.is_available() else "cpu"
    gpu_dtype: str = "float16" if torch.cuda.is_available() else "float32"
    keyframe_save_workers: int = 1  # 1 background thread for lightweight, zero-lag async JPEG disk writes

    # Server settings
    server_host: str = "0.0.0.0"
    server_port: int = 9090

    def __post_init__(self):
        self.storage_dir = self.project_root / "storage"
        self.videos_dir = self.storage_dir / "videos"
        self.keyframes_dir = self.storage_dir / "keyframes"
        self.audio_dir = self.storage_dir / "audio"
        self.artifacts_dir = self.storage_dir / "artifacts"
        self.group_l_artifacts_dir = self.artifacts_dir / "group_l"
        self.hls_dir = self.storage_dir / "hls"
        # Small JPEG copies of keyframes for result grids (made on first request).
        self.thumbs_dir = self.storage_dir / "thumbs"
        self.frontend_dir = self.project_root / "frontend"

        # Ensure storage subdirectories exist
        for directory in [self.videos_dir, self.keyframes_dir, self.audio_dir, self.artifacts_dir, self.hls_dir]:
            directory.mkdir(parents=True, exist_ok=True)


# Global singleton configuration instance
CONFIG = AppConfig()
