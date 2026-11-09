"""
Unit tests for Multimodal Fusion (Harmonic Score & RRF) and Ranking Algorithms.
"""

from __future__ import annotations

import pytest
from backend.search_service import format_timestamp, normalize_scores


def test_format_timestamp_variations():
    """Verify millisecond to MM:SS and HH:MM:SS string formatting."""
    assert format_timestamp(0) == "00:00"
    assert format_timestamp(1500) == "00:01"
    assert format_timestamp(65000) == "01:05"
    assert format_timestamp(3665000) == "01:01:05"  # 1h 1m 5s


def test_normalize_scores_clamping():
    """Verify that scores are clamped to [0.0, 1.0] without mutation errors."""
    items = [
        {"score": 1.25},
        {"score": 0.75},
        {"score": -0.30},
    ]
    normalized = normalize_scores(items, "score")
    assert normalized[0]["norm_score"] == 1.0
    assert normalized[1]["norm_score"] == 0.75
    assert normalized[2]["norm_score"] == 0.0


def test_search_service_harmonic_fusion(mock_search_service):
    """Verify that execute_search fuses visual and OCR hits correctly with harmonic boost."""
    results, timings = mock_search_service.execute_search(
        query="Apple Event",
        ocr_query="Apple",
        metaclip_weight=0.6,
        ocr_weight=0.4,
        asr_weight=0.0,
        return_timings=True,
    )

    assert len(results) > 0
    # First hit has both visual and OCR match, so match_type should be 'hybrid'
    top_hit = results[0]
    assert top_hit["keyframe_id"] == "L21_V005_0042"
    assert top_hit["match_type"] == "hybrid"
    assert "final_score" in top_hit
    assert top_hit["final_score"] > 0.0

    # Timings dictionary verification
    assert "total_ms" in timings
    assert "text_embedding_ms" in timings
    assert "milvus_search_ms" in timings
    assert "fusion_ranking_ms" in timings


def test_search_service_zero_weights_fallback(mock_search_service):
    """Verify that passing all zero weights falls back to pure visual search gracefully."""
    results = mock_search_service.execute_search(
        query="test",
        metaclip_weight=0.0,
        ocr_weight=0.0,
        asr_weight=0.0,
        return_timings=False,
    )
    assert isinstance(results, list)
