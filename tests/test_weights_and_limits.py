"""
Default weights (Text 100 / OCR 50 / ASR 50) shared only among the boxes that hold a query,
request limits (top_k, negative weights) and durable Milvus deletes.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np

from backend.config import AppConfig
from backend.milvus_manager import MilvusManager
from backend.search_service import SearchService


def _hit(kid, **extra):
    return {"keyframe_id": kid, "video_id": "V", "timestamp_ms": 1000, "frame_idx": 25, "image_path": f"{kid}.jpg", **extra}


def _service():
    milvus = MagicMock()
    milvus.search_vector.return_value = [_hit("K_vis", score=1.0)]
    milvus.search_text.side_effect = lambda field, kw, limit, video_id=None: (
        [_hit("K_ocr", ocr_text="giá xăng")] if field == "ocr_text" else [_hit("K_asr", asr_text="tai nạn")]
    )
    embedder = MagicMock()
    embedder.encode_text.return_value = np.ones(4, dtype=np.float32) / 2
    return SearchService(AppConfig(), milvus_manager=milvus, embedder=embedder), milvus


def _scores(results):
    return {r["keyframe_id"]: r["final_score"] for r in results}


def test_single_box_counts_100_percent_with_default_weights():
    service, _ = _service()
    assert _scores(service.execute_search(ocr_query="giá xăng"))["K_ocr"] == 1.0
    assert _scores(service.execute_search(asr_query="tai nạn"))["K_asr"] == 1.0
    assert _scores(service.execute_search(query="đám cháy"))["K_vis"] == 1.0


def test_three_boxes_split_100_50_50():
    service, _ = _service()
    scores = _scores(service.execute_search(query="đám cháy", ocr_query="giá xăng", asr_query="tai nạn"))
    assert scores["K_vis"] == 0.5    # 1.0 / (1.0 + 0.5 + 0.5)
    assert scores["K_ocr"] == 0.25   # 0.5 / 2.0
    assert scores["K_asr"] == 0.25


def test_ocr_and_asr_alone_split_evenly():
    service, milvus = _service()
    scores = _scores(service.execute_search(ocr_query="giá xăng", asr_query="tai nạn"))
    assert scores == {"K_ocr": 0.5, "K_asr": 0.5}
    milvus.search_vector.assert_not_called()  # no text query -> no visual search


def test_zero_sliders_on_filled_boxes_share_equally():
    service, _ = _service()
    scores = _scores(service.execute_search(ocr_query="giá xăng", asr_query="tai nạn", ocr_weight=0, asr_weight=0))
    assert scores == {"K_ocr": 0.5, "K_asr": 0.5}
    assert service.execute_search(query="", ocr_query="  ") == []


def test_top_k_and_weights_are_clamped_by_the_api():
    from backend.server import MAX_TOP_K, SearchRequest

    assert SearchRequest(top_k=100000).top_k == MAX_TOP_K
    assert SearchRequest(top_k=-5).top_k == 1
    assert SearchRequest(top_k="abc").top_k == 60
    req = SearchRequest(ocr_weight=-1)
    assert req.ocr_weight == 0.0
    defaults = SearchRequest()
    assert (defaults.metaclip_weight, defaults.ocr_weight, defaults.asr_weight) == (1.0, 0.5, 0.5)


def test_delete_video_flushes_so_deletes_survive_restart():
    mgr = MilvusManager.__new__(MilvusManager)
    mgr._collection = MagicMock()
    mgr._text_collection = MagicMock()
    mgr.ensure_connected = MagicMock(return_value=True)
    mgr.has_text_collection = MagicMock(return_value=True)
    mgr.delete_video("V1")
    mgr._collection.flush.assert_called_once()
    mgr._text_collection.flush.assert_called_once()
