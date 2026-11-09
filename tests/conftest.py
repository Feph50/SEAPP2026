"""
Pytest fixtures and configuration for SEAPP 2026 Test Suite.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
from unittest.mock import MagicMock
import numpy as np
import pytest
from starlette.testclient import TestClient

# Unit tests never load the multilingual text model (slow, needs a download); tests that cover
# meaning-based search inject a fake embedder instead.
os.environ.setdefault("SEAPP_SEMANTIC_TEXT", "0")

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import AppConfig
from backend.search_service import SearchService


@pytest.fixture(scope="session")
def app_config() -> AppConfig:
    """Provides a standard test AppConfig instance."""
    return AppConfig()


@pytest.fixture
def mock_embedding_vector() -> np.ndarray:
    """Generates a reproducible 512-dimensional L2-normalized vector."""
    np.random.seed(42)
    vec = np.random.randn(512).astype(np.float32)
    norm = np.linalg.norm(vec)
    return vec / norm


@pytest.fixture
def mock_milvus_manager(mock_embedding_vector: np.ndarray) -> MagicMock:
    """Provides a mock MilvusManager with realistic responses."""
    mgr = MagicMock()
    mgr.is_connected.return_value = True
    mgr.connect.return_value = True
    mgr.get_stats.return_value = {
        "collection_name": "seapp_video_moments_test",
        "total_entities": 38000,
        "embedding_dim": 512,
    }

    # Mock search_vector response
    mgr.search_vector.return_value = [
        {
            "id": 1,
            "video_id": "L21_V005",
            "keyframe_id": "L21_V005_0042",
            "timestamp_ms": 42000,
            "frame_idx": 42,
            "image_path": "storage/keyframes/L21_V005/k_00042.jpg",
            "score": 0.88,
            "ocr_text": "Apple Special Event",
            "asr_text": "Good morning and welcome",
        },
        {
            "id": 2,
            "video_id": "L21_V005",
            "keyframe_id": "L21_V005_0043",
            "timestamp_ms": 43000,
            "frame_idx": 43,
            "image_path": "storage/keyframes/L21_V005/k_00043.jpg",
            "score": 0.82,
            "ocr_text": "Steve Jobs Theater",
            "asr_text": "We are excited to share",
        },
    ]

    # Mock search_text response
    mgr.search_text.return_value = [
        {
            "id": 1,
            "video_id": "L21_V005",
            "keyframe_id": "L21_V005_0042",
            "timestamp_ms": 42000,
            "frame_idx": 42,
            "image_path": "storage/keyframes/L21_V005/k_00042.jpg",
            "score": 1.0,
            "ocr_text": "Apple Special Event",
            "asr_text": "Good morning and welcome",
        }
    ]

    return mgr


@pytest.fixture
def mock_embedder(mock_embedding_vector: np.ndarray) -> MagicMock:
    """Provides a mock MetaClipEmbedder returning 512-dim vectors."""
    embedder = MagicMock()
    embedder.encode_text.return_value = mock_embedding_vector
    embedder.encode_frames.return_value = np.tile(mock_embedding_vector, (2, 1))
    return embedder


@pytest.fixture
def mock_search_service(app_config: AppConfig, mock_milvus_manager: MagicMock, mock_embedder: MagicMock) -> SearchService:
    """Constructs a SearchService wired with mocked Milvus and Embedder."""
    return SearchService(
        config=app_config,
        milvus_manager=mock_milvus_manager,
        embedder=mock_embedder,
    )
