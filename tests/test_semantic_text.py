"""
Tests for meaning-based OCR/ASR search: text units, fusion with keyword hits, dedupe and filters.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np

from backend.config import AppConfig
from backend.milvus_manager import MilvusManager
from backend.search_service import SearchService
from backend.text_units import build_text_units, content_key, similar_keys

KEYFRAMES = [
    {"keyframe_id": "V_0", "timestamp_ms": 0, "frame_idx": 0, "image_path": "V/0.jpg"},
    {"keyframe_id": "V_1", "timestamp_ms": 30_000, "frame_idx": 750, "image_path": "V/1.jpg"},
    {"keyframe_id": "V_2", "timestamp_ms": 60_000, "frame_idx": 1500, "image_path": "V/2.jpg"},
    {"keyframe_id": "V_3", "timestamp_ms": 90_000, "frame_idx": 2250, "image_path": "V/3.jpg"},
]


def test_build_text_units_asr_and_ocr():
    segments = [
        {"start_ms": 45_000, "end_ms": 48_000, "text_raw": "kẻ gian lẻn vào tiệm vàng"},
        {"start_ms": 50_000, "end_ms": 50_500, "text_raw": "ừ"},  # too short to mean anything
    ]
    ocr = {
        "V_0": "18:50:01 | Cảnh báo mưa dông",
        "V_1": "18:50:31 | __ | Cảnh báo mưa dông",  # same caption, clock changed
        "V_2": "",
        "V_3": "Giá xăng tăng mạnh",
    }
    units = build_text_units("V", KEYFRAMES, segments, ocr)
    asr = [u for u in units if u["source"] == "asr"]
    ocr_units = [u for u in units if u["source"] == "ocr"]
    assert len(asr) == 1
    assert asr[0]["keyframe_id"] == "V_1" and asr[0]["start_ms"] == 45_000  # slide on screen at 45s
    assert [u["keyframe_id"] for u in ocr_units] == ["V_0", "V_3"]
    assert ocr_units[0]["end_ms"] == 60_000  # caption lasted until the blank frame


def test_content_key_ignores_clocks_and_noise():
    assert content_key("18:50:01 | __ | Nguy cơ núi lửa") == "nguy co nui lua"
    assert similar_keys("nguy co nui lua phun trao iceland", "nguy co nui lua phun trao icelan")
    assert not similar_keys("gia xang tang", "mua dong lon")


class FakeEmbedder:
    def encode_query(self, text):
        return np.ones(4, dtype=np.float32) / 2


def _unit(kid, sim, text, start_ms, source="asr", video="V"):
    return {
        "video_id": video, "keyframe_id": kid, "source": source, "start_ms": start_ms, "end_ms": start_ms + 2000,
        "timestamp_ms": 0, "frame_idx": 0, "image_path": f"{kid}.jpg", "text": text, "similarity": sim,
    }


def test_semantic_asr_hits_merge_and_dedupe(mock_embedder):
    milvus = MagicMock()
    milvus.search_text.return_value = [
        {"keyframe_id": "K_kw", "video_id": "V", "timestamp_ms": 5000, "asr_text": "tai nạn giao thông"}
    ]
    milvus.search_text_units.return_value = [
        _unit("K_sem", 0.88, "cú va chạm mạnh khiến người đàn ông bị thương", 12_000),
        _unit("K_sem2", 0.87, "cú va chạm mạnh khiến người đàn ông bị thương nặng", 14_000),  # same moment
        _unit("K_kw", 0.86, "tai nạn giao thông", 5_000),
    ]
    service = SearchService(AppConfig(), milvus_manager=milvus, embedder=mock_embedder, text_embedder=FakeEmbedder())
    results = service.execute_search(asr_query="xe cộ va chạm", metaclip_weight=0, ocr_weight=0, asr_weight=1)
    by_kid = {r["keyframe_id"]: r for r in results}

    assert by_kid["K_kw"]["asr_score"] == 1.0  # exact keyword hit keeps the top score
    assert 0 < by_kid["K_sem"]["asr_score"] < 1.0
    assert by_kid["K_sem"]["asr_start_ms"] == 12_000  # jumps to the matched sentence
    assert by_kid["K_sem"]["asr_matched_text"].startswith("cú va chạm")
    assert "K_sem2" not in by_kid  # near-identical sentence 2s later is the same moment
    assert results[0]["keyframe_id"] == "K_kw"
    kwargs = milvus.search_text_units.call_args.kwargs
    assert kwargs["source"] == "asr" and kwargs["min_similarity"] == AppConfig().text_min_similarity


def test_no_text_embedder_means_keyword_only(mock_embedder):
    milvus = MagicMock()
    milvus.search_text.return_value = []
    service = SearchService(AppConfig(), milvus_manager=milvus, embedder=mock_embedder)
    assert service.execute_search(ocr_query="abc", metaclip_weight=0, ocr_weight=1, asr_weight=0) == []
    milvus.search_text_units.assert_not_called()


def test_search_text_units_filters_and_threshold():
    mgr = MilvusManager.__new__(MilvusManager)
    mgr.ensure_connected = MagicMock(return_value=True)
    mgr.has_text_collection = MagicMock(return_value=True)
    hit_good, hit_weak = MagicMock(), MagicMock()
    hit_good.score, hit_weak.score = 0.9, 0.7
    hit_good.entity.get.side_effect = lambda k: {"video_id": "V", "keyframe_id": "K"}.get(k, 0)
    hit_weak.entity.get.side_effect = lambda k: {"video_id": "V", "keyframe_id": "W"}.get(k, 0)
    mgr._text_collection = MagicMock()
    mgr._text_collection.search.return_value = [[hit_good, hit_weak]]

    hits = mgr.search_text_units(np.zeros(4), top_k=5, source="ocr", video_id='x" or "', min_similarity=0.8)
    assert [h["keyframe_id"] for h in hits] == ["K"]
    expr = mgr._text_collection.search.call_args.kwargs["expr"]
    assert expr == 'source == "ocr" and video_id == "x\\" or \\""'
