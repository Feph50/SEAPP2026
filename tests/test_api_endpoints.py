"""
Integration tests for FastAPI application endpoints, health checks, and Prometheus metrics.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch
import pytest
from starlette.testclient import TestClient

from backend.config import AppConfig
from backend.server import AppServer


@pytest.fixture(scope="module")
def client():
    """Provides a lightweight TestClient with mocked heavyweight neural models."""
    with patch("backend.server.MilvusManager") as MockMilvus, \
         patch("backend.server.MetaClipEmbedder") as MockEmbedder, \
         patch("backend.server.PPOCREngine") as MockOCR, \
         patch("backend.server.ChunkFormerASR") as MockASR, \
         patch("backend.server.KeyframeExtractor") as MockExtractor, \
         patch.object(AppServer, "_load_frame_cache"):

        mock_milvus_instance = MagicMock()
        mock_milvus_instance.connect.return_value = True
        mock_milvus_instance.get_stats.return_value = {
            "collection_name": "seapp_video_moments",
            "total_entities": 38000,
        }
        MockMilvus.return_value = mock_milvus_instance

        server = AppServer(AppConfig())

        # Wire a mock search service for predictable search endpoint responses
        mock_searcher = MagicMock()
        mock_searcher.execute_search.return_value = (
            [
                {
                    "keyframe_id": "L21_V005_0001",
                    "video_id": "L21_V005",
                    "score": 0.95,
                    "final_score": 0.95,
                    "frame_idx": 1,
                    "timestamp_ms": 1000,
                    "timestamp_formatted": "00:01",
                    "ocr_text": "SEAPP 2026",
                    "asr_text": "Xin chào các bạn",
                    "match_type": "hybrid",
                }
            ],
            {
                "text_embedding_ms": 12.5,
                "milvus_search_ms": 8.2,
                "text_search_ms": 1.1,
                "fusion_ranking_ms": 0.4,
                "total_ms": 22.2,
            },
        )
        server.search_service = mock_searcher

        with TestClient(server.app) as test_client:
            yield test_client


def test_health_check_endpoint(client):
    """Verify that /api/health returns 200 OK and valid JSON."""
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert "milvus_stats" in data


def test_prometheus_metrics_endpoint(client):
    """Verify that /metrics endpoint exposes valid Prometheus text format."""
    res = client.get("/metrics")
    assert res.status_code == 200
    content = res.text
    # Should include Prometheus metric declarations
    assert "seapp_search_requests_total" in content
    assert "seapp_search_latency_seconds" in content


def test_search_endpoint(client):
    """Verify that /api/search processes query and returns structured results."""
    payload = {
        "query": "Apple Event Keynote",
        "ocr_query": "Apple",
        "metaclip_weight": 0.6,
        "ocr_weight": 0.4,
        "top_k": 10,
    }
    res = client.post("/api/search", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert "hits" in data
    assert len(data["hits"]) == 1
    assert data["hits"][0]["keyframe_id"] == "L21_V005_0001"
    assert "timings_ms" in data


def test_translate_query_endpoint(client):
    """Verify /translate-query returns unchanged text with low latency."""
    res = client.post("/translate-query", json={"text": "xe hơi màu đỏ"})
    assert res.status_code == 200
    assert res.json()["translation"] == "xe hơi màu đỏ"
