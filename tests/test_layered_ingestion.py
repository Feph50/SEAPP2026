"""
Tests for layered ingestion: searchable-by-image before OCR/ASR, OCR reuse for
near-duplicate frames, row replacement, step timings and failure handling.
"""

from __future__ import annotations

import json
import threading
from unittest.mock import MagicMock

import numpy as np
import pytest

from backend.config import AppConfig
from backend.ingestion_pipeline import VideoIngestionPipeline, plan_ocr_reuse
from backend.milvus_manager import MilvusManager


def _unit(v):
    v = np.asarray(v, dtype=np.float32)
    return v / np.linalg.norm(v)


def test_plan_ocr_reuse_groups_near_duplicates():
    a, a2, b = _unit([1, 0, 0]), _unit([1, 0.05, 0]), _unit([0, 1, 0])
    emb = np.stack([a, a2, a2, b, a])
    assert plan_ocr_reuse(emb, 0.97) == [0, 0, 0, 3, 4]
    assert plan_ocr_reuse(emb, 1.0) == [0, 1, 2, 3, 4]  # 1.0 disables reuse


@pytest.fixture
def pipeline(tmp_path):
    config = AppConfig()
    config.videos_dir = tmp_path / "videos"
    config.audio_dir = tmp_path / "audio"
    config.artifacts_dir = tmp_path / "artifacts"
    config.group_l_artifacts_dir = tmp_path / "artifacts" / "group_l"
    for d in (config.videos_dir, config.audio_dir):
        d.mkdir(parents=True)
    config.asr_parallel = "1"
    config.ocr_reuse_similarity = 0.97

    events = []
    keyframes = [
        {"keyframe_id": f"V_{i}", "timestamp_ms": i * 10_000, "frame_idx": i * 250,
         "image_path": f"V/{i}.jpg", "full_image_path": f"/tmp/V/{i}.jpg"}
        for i in range(4)
    ]
    extractor = MagicMock()
    extractor.extract_keyframes.return_value = keyframes
    embedder = MagicMock()
    # frames 0,1 identical (slide A), 2 different, 3 identical to 2
    embedder.encode_frames.return_value = np.stack([_unit([1, 0]), _unit([1, 0]), _unit([0, 1]), _unit([0, 1])])

    milvus = MagicMock()
    inserted = []

    def insert_entities(rows):
        events.append(("insert", all(r["ocr_text"] == "" for r in rows)))
        inserted.append(rows)
        return list(range(len(inserted) * 100, len(inserted) * 100 + len(rows)))

    milvus.insert_entities.side_effect = insert_entities
    milvus.delete_ids.side_effect = lambda ids: events.append(("delete", list(ids)))

    ocr = MagicMock()

    def process_frames(paths):
        events.append(("ocr", list(paths)))
        return [f"text of {p}" for p in paths]

    ocr.process_frames.side_effect = process_frames

    def extract_audio(video_path, wav):
        wav.write_bytes(b"RIFF")
        return True

    asr = MagicMock()
    asr.extract_audio.side_effect = extract_audio
    asr.transcribe.return_value = [{"start_ms": 21_000, "end_ms": 23_000, "text_raw": "xin chào"}]

    pipe = VideoIngestionPipeline(
        config, milvus_manager=milvus, embedder=embedder, ocr_engine=ocr,
        asr_engine=asr, keyframe_extractor=extractor,
    )
    pipe._test = {"events": events, "inserted": inserted, "config": config, "asr": asr, "ocr": ocr}
    return pipe


def test_layered_ingestion_order_reuse_and_manifest(pipeline, tmp_path):
    progress = []
    result = pipeline.process_video(
        tmp_path / "v.mp4", "V",
        progress_callback=lambda step, total, msg, pct, **info: progress.append((step, pct, info.get("searchable"))),
    )
    events = pipeline._test["events"]
    # 1) visual-only rows first, 2) OCR only on frames 0 and 2, 3) full rows, 4) old rows deleted
    assert events[0] == ("insert", True)
    assert events[1] == ("ocr", ["/tmp/V/0.jpg", "/tmp/V/2.jpg"])
    assert events[2] == ("insert", False)
    assert events[3] == ("delete", [100, 101, 102, 103])

    full_rows = pipeline._test["inserted"][1]
    assert full_rows[1]["ocr_text"].startswith("text of /tmp/V/0.jpg")  # reused from frame 0
    assert full_rows[3]["ocr_text"].startswith("text of /tmp/V/2.jpg")  # reused from frame 2
    assert full_rows[2]["asr_text"].startswith("xin chào")  # 21s falls in frame 2's span

    first_searchable = next(i for i, p in enumerate(progress) if p[2])
    assert progress[first_searchable][0] == 2  # searchable right after the MetaCLIP step
    assert progress[-1][1] == 100

    manifest = json.loads((pipeline._test["config"].videos_dir / "V_manifest.json").read_text(encoding="utf-8"))
    assert manifest["ocr_frames_processed"] == 2 and manifest["ocr_frames_reused"] == 2
    assert manifest["asr_segments_count"] == 1
    for key in ("keyframes", "metaclip", "ocr", "asr", "audio_extract", "time_to_searchable", "total"):
        assert key in manifest["step_seconds"], key
    assert result["manifest"]["time_to_searchable_seconds"] <= result["manifest"]["elapsed_seconds"]


def test_sequential_asr_mode_runs_asr_before_ocr(pipeline, tmp_path):
    pipeline.config.asr_parallel = "0"
    order = []
    pipeline._test["asr"].transcribe.side_effect = lambda *a, **k: order.append("asr") or []
    pipeline._test["ocr"].process_frames.side_effect = lambda paths: order.append("ocr") or [""] * len(paths)
    pipeline.process_video(tmp_path / "v.mp4", "V")
    assert order == ["asr", "ocr"]


def test_early_failure_releases_asr_thread(pipeline, tmp_path):
    pipeline.config.asr_parallel = "0"
    pipeline.extractor.extract_keyframes.return_value = []
    before = threading.active_count()
    with pytest.raises(RuntimeError):
        pipeline.process_video(tmp_path / "v.mp4", "V")
    for t in threading.enumerate():
        if t.name == "asr-V":
            t.join(timeout=2)
            assert not t.is_alive()
    pipeline._test["asr"].transcribe.assert_not_called()
    assert threading.active_count() <= before


def test_delete_ids_chunks():
    mgr = MilvusManager.__new__(MilvusManager)
    mgr._collection = MagicMock()
    mgr.ensure_connected = MagicMock(return_value=True)
    mgr.delete_ids(list(range(2500)), chunk_size=1000)
    calls = [c.args[0] for c in mgr._collection.delete.call_args_list]
    assert len(calls) == 3
    assert calls[0].startswith("id in [0, 1, 2") and calls[2].endswith("2499]")


def test_text_units_indexed_when_embedder_present(pipeline, tmp_path):
    embedder = MagicMock()
    embedder.encode_passages.side_effect = lambda texts, batch_size=64: np.zeros((len(texts), 4), dtype=np.float32)
    pipeline.text_embedder = embedder
    pipeline.milvus.insert_text_units.side_effect = lambda units: len(units)
    pipeline._test["ocr"].process_frames.side_effect = lambda paths: ["Cảnh báo mưa dông lớn"] * len(paths)
    result = pipeline.process_video(tmp_path / "v.mp4", "V")
    units = pipeline.milvus.insert_text_units.call_args.args[0]
    assert {u["source"] for u in units} == {"asr", "ocr"}
    assert result["manifest"]["text_units_count"] == len(units)
    assert "text_index" in result["manifest"]["step_seconds"]
