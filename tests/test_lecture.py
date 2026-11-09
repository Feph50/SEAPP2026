"""
Tests for lecture features: slide-span ASR mapping, exact phrase timestamps,
automatic chapters, truncation-safe storage and the /chapters endpoint.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import numpy as np
from starlette.testclient import TestClient

from backend.config import AppConfig
from backend.lecture import (
    assign_segments_to_keyframes,
    build_chapters,
    find_phrase_start,
    fit_with_normalized,
)
from backend.search_service import SearchService
from backend.text_norm import NORMALIZED_SEPARATOR


def test_speech_during_long_slide_maps_to_that_slide():
    keyframes = [
        {"keyframe_id": "k0", "timestamp_ms": 0},
        {"keyframe_id": "k1", "timestamp_ms": 60_000},   # slide stays 3 minutes
        {"keyframe_id": "k2", "timestamp_ms": 240_000},
    ]
    segments = [
        {"start_ms": 150_000, "end_ms": 155_000, "text_raw": "định lý Bayes"},  # mid-slide
        {"start_ms": 59_500, "end_ms": 62_000, "text_raw": "chuyển slide"},      # spans the cut
    ]
    mapping = assign_segments_to_keyframes(keyframes, segments)
    assert mapping["k1"] == ["định lý Bayes", "chuyển slide"]
    assert mapping["k0"] == ["chuyển slide"]
    assert mapping["k2"] == []


def test_find_phrase_start_prefers_segment_after_keyframe():
    segments = [
        {"start_ms": 10_000, "end_ms": 12_000, "text": "Định lý Bayes là gì"},
        {"start_ms": 95_000, "end_ms": 99_000, "text": "áp dụng ĐỊNH LÝ BAYES"},
        {"start_ms": 300_000, "end_ms": 301_000, "text": "định lý bayes lần nữa"},
    ]
    assert find_phrase_start(segments, "dinh ly bayes", 90_000) == {"start_ms": 95_000, "end_ms": 99_000}
    assert find_phrase_start(segments, "không có", 0) is None


def test_fit_with_normalized_keeps_folded_copy():
    stored = fit_with_normalized("Hà Nội " * 2000)
    assert len(stored.encode("utf-8")) <= 8000  # Milvus counts bytes, not characters
    heavy = fit_with_normalized("Đường ướt mưa " * 1500)
    assert len(heavy.encode("utf-8")) <= 8000 and NORMALIZED_SEPARATOR in heavy
    raw, folded = stored.split(NORMALIZED_SEPARATOR)
    assert folded.startswith("ha noi")
    assert fit_with_normalized("   ") == ""


def test_build_chapters_splits_on_slide_change_and_names_them():
    frames = []
    for i in range(6):  # slide A for 60s, with a changing clock
        frames.append({"keyframe_id": f"a{i}", "timestamp_ms": i * 10_000, "ocr_text": f"10:0{i} | Giới thiệu môn học máy"})
    for i in range(6):  # slide B
        frames.append({"keyframe_id": f"b{i}", "timestamp_ms": 60_000 + i * 10_000, "ocr_text": f"10:1{i} | Hồi quy tuyến tính đơn biến"})
    for i in range(6):  # no text on screen
        frames.append({"keyframe_id": f"c{i}", "timestamp_ms": 120_000 + i * 10_000, "ocr_text": ""})
    segments = [{"start_ms": 125_000, "end_ms": 130_000, "text": "bây giờ chúng ta làm bài tập"}]

    chapters = build_chapters(frames, segments, min_chapter_ms=20_000)
    assert [c["title"] for c in chapters] == [
        "Giới thiệu môn học máy",
        "Hồi quy tuyến tính đơn biến",
        "bây giờ chúng ta làm bài tập",
    ]
    assert [c["start_ms"] for c in chapters] == [0, 60_000, 120_000]
    assert chapters[2]["title_source"] == "asr"
    assert [c["index"] for c in chapters] == [1, 2, 3]
    assert build_chapters([]) == []


def test_asr_hits_jump_to_spoken_second(mock_embedder):
    milvus = MagicMock()
    milvus.search_text.return_value = [
        {"keyframe_id": "L1_0001", "video_id": "L1", "timestamp_ms": 60_000, "asr_text": "..."}
    ]
    loader = MagicMock(return_value=[{"start_ms": 151_000, "end_ms": 155_000, "text": "định lý Bayes"}])
    service = SearchService(AppConfig(), milvus_manager=milvus, embedder=mock_embedder, asr_segment_loader=loader)
    results = service.execute_search(asr_query="dinh ly bayes", metaclip_weight=0, ocr_weight=0, asr_weight=1)
    assert results[0]["asr_start_ms"] == 151_000
    assert results[0]["asr_end_ms"] == 155_000
    loader.assert_called_once_with("L1")


def test_chapters_endpoint():
    from backend.server import AppServer

    with patch("backend.server.MilvusManager") as MockMilvus, \
         patch("backend.server.MetaClipEmbedder"), \
         patch("backend.server.PPOCREngine"), \
         patch("backend.server.ChunkFormerASR"), \
         patch("backend.server.KeyframeExtractor"), \
         patch.object(AppServer, "_load_frame_cache"):
        milvus = MagicMock()
        milvus.collection.query.return_value = [
            {"keyframe_id": "V_1", "timestamp_ms": 0, "ocr_text": f"Chương một mở đầu{NORMALIZED_SEPARATOR}chuong mot mo dau"},
        ]
        MockMilvus.return_value = milvus
        server = AppServer(AppConfig())
        server.get_asr_segments = MagicMock(return_value=[])
        with TestClient(server.app) as client:
            data = client.get("/api/videos/V/chapters").json()
            assert data["chapters"][0]["title"] == "Chương một mở đầu"
            client.get("/api/videos/V/chapters")
            assert milvus.collection.query.call_count == 1  # cached
            server.forget_video_caches("V")
            client.get("/api/videos/V/chapters")
            assert milvus.collection.query.call_count == 2
            assert client.get("/api/videos/a..b/chapters").status_code == 400
