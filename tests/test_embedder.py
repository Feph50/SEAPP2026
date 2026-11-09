"""
Unit tests for MetaCLIP-2 Embedder and vector mathematical properties.
"""

from __future__ import annotations

import numpy as np
import pytest
from backend.embedder import l2_normalize


def test_l2_normalize_unit_length():
    """Verify that l2_normalize produces vectors with Euclidean norm of exactly 1.0."""
    raw = np.array([3.0, 4.0], dtype=np.float32)
    normalized = l2_normalize(raw)
    norm = np.linalg.norm(normalized)
    assert np.isclose(norm, 1.0, atol=1e-6)
    assert np.allclose(normalized, np.array([0.6, 0.8], dtype=np.float32))


def test_l2_normalize_batch():
    """Verify that l2_normalize correctly operates across 2D batches along the last axis."""
    batch = np.array([
        [1.0, 2.0, 3.0],
        [4.0, 5.0, 6.0],
    ], dtype=np.float32)
    norm_batch = l2_normalize(batch)
    norms = np.linalg.norm(norm_batch, axis=-1)
    assert np.allclose(norms, np.ones(2, dtype=np.float32), atol=1e-6)


def test_l2_normalize_zero_vector_stability():
    """Verify numerical stability when normalizing zero vectors without NaN / DivByZero."""
    zeros = np.zeros(512, dtype=np.float32)
    norm_zeros = l2_normalize(zeros)
    assert not np.isnan(norm_zeros).any()
    assert not np.isinf(norm_zeros).any()


def test_mock_embedder_dimension_and_norm(mock_embedder):
    """Verify that mock embedder returns 512-dim vectors with valid unit norm."""
    vec = mock_embedder.encode_text("An iPhone sitting on a wooden desk")
    assert isinstance(vec, np.ndarray)
    assert vec.shape == (512,)
    assert np.isclose(np.linalg.norm(vec), 1.0, atol=1e-5)
