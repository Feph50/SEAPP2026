"""
Tests for streamed uploads (unique ids, size/extension limits), /shot-context,
/team/user/stats and the readiness checks returned by /api/health.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from starlette.testclient import TestClient

from backend.config import AppConfig


@pytest.fixture
def server_client(tmp_path, monkeypatch):
    # TestClient is not a loopback address; most tests exercise the upload logic itself.
    monkeypatch.setenv("SEAPP_ALLOW_REMOTE_UPLOAD", "1")
    from backend.server import AppServer

    config = AppConfig()
    config.videos_dir = tmp_path / "videos"
    config.keyframes_dir = tmp_path / "keyframes"
    config.videos_dir.mkdir()
    config.keyframes_dir.mkdir()

    with patch("backend.server.MilvusManager") as MockMilvus, \
         patch("backend.server.MetaClipEmbedder"), \
         patch("backend.server.PPOCREngine"), \
         patch("backend.server.ChunkFormerASR"), \
         patch("backend.server.KeyframeExtractor"), \
         patch.object(AppServer, "_load_frame_cache"):
        MockMilvus.return_value = MagicMock()
        server = AppServer(config)
        server.pipeline = MagicMock()
        server.pipeline.process_video.return_value = {"keyframes": []}
        server.ensure_hls_stream = MagicMock()
        with patch("subprocess.run", side_effect=RuntimeError("no ffmpeg in tests")), \
             TestClient(server.app) as client:
            client.server = server
            yield client


def _upload(client, name="clip.mp4", data=b"fake-video-bytes", **form):
    return client.post("/api/upload", files={"file": (name, data, "video/mp4")}, data=form)


def test_upload_streams_to_disk_and_picks_unique_ids(server_client):
    config = server_client.server.config
    (config.videos_dir / "clip.mp4").write_bytes(b"existing")  # e.g. a system video with the same name

    first = _upload(server_client)
    assert first.status_code == 200
    assert first.json()["video_id"] == "clip_2"
    assert (config.videos_dir / "clip_2.mp4").read_bytes() == b"fake-video-bytes"
    assert (config.videos_dir / "clip.mp4").read_bytes() == b"existing"  # never overwritten

    second = _upload(server_client)
    assert second.json()["video_id"] == "clip_3"

    server_client.server.pipeline.process_video.assert_called()
    assert server_client.server._reserved_video_ids == set()  # released after ingestion


def test_upload_rejects_bad_extension_and_empty_file(server_client):
    assert _upload(server_client, name="notes.txt").status_code == 400
    assert _upload(server_client, data=b"").status_code == 400
    assert list(server_client.server.config.videos_dir.iterdir()) == []


def test_upload_size_limit(server_client, monkeypatch):
    monkeypatch.setenv("SEAPP_MAX_UPLOAD_MB", "1")
    res = _upload(server_client, data=b"x" * (1024 * 1024 + 1))
    assert res.status_code == 413
    assert list(server_client.server.config.videos_dir.iterdir()) == []
    assert server_client.server._reserved_video_ids == set()


def test_shot_context_returns_window_around_shot(server_client):
    frames = [
        {"keyframe_id": f"V1_{i}", "video_id": "V1", "shot_id": str(i // 2), "timestamp_ms": i * 1000}
        for i in range(100)
    ]  # 50 shots, 2 frames each
    server_client.server.frame_cache.get = MagicMock(return_value=frames)

    res = server_client.get("/shot-context/V1/30?count=24")
    assert res.status_code == 200
    out = res.json()["frames"]
    assert len(out) == 24
    assert len({f["shot_id"] for f in out}) == 24  # one frame per shot
    current = [f for f in out if f["is_candidate"]]
    assert len(current) == 1 and current[0]["shot_id"] == "30"
    assert not any("is_candidate" in f for f in frames)  # cached frames are not mutated

    assert server_client.get("/shot-context/a..b/1").status_code == 400


def test_team_stats_stub(server_client):
    data = server_client.get("/team/user/stats?name=x").json()
    assert data["personal_history"] == [] and data["leaderboard"] == []


def test_health_reports_checks(server_client):
    server_client.server.milvus.connect.return_value = True
    server_client.server.milvus.get_stats.return_value = {"total_entities": 10}
    data = server_client.get("/api/health").json()
    names = {c["name"] for c in data["checks"]}
    assert {"Milvus", "GPU", "FFmpeg", "Ổ đĩa"} <= names
    milvus = next(c for c in data["checks"] if c["name"] == "Milvus")
    assert milvus["ok"] is True


def test_failed_ingestion_removes_the_upload(server_client):
    server = server_client.server
    server.pipeline.process_video.side_effect = RuntimeError("Cannot open video file")
    res = _upload(server_client, name="broken.mp4")
    assert res.status_code == 200
    job = server_client.get(f"/api/progress/{res.json()['job_id']}").json()
    assert job["status"] == "failed"
    assert not (server.config.videos_dir / "broken.mp4").exists()  # no orphan file left behind
    server.milvus.delete_video.assert_called_with("broken")


def test_direct_upload_is_limited_to_the_booth_pc(server_client, monkeypatch):
    monkeypatch.delenv("SEAPP_ALLOW_REMOTE_UPLOAD", raising=False)
    res = _upload(server_client)  # TestClient connects from a non-loopback address
    assert res.status_code == 403 and "QR" in res.json()["detail"]
    assert list(server_client.server.config.videos_dir.iterdir()) == []

    # Phones still upload through a QR token. The session is created by someone allowed to
    # upload (simulated here); the phone itself only needs the token.
    monkeypatch.setenv("SEAPP_ALLOW_REMOTE_UPLOAD", "1")
    token = server_client.post("/api/phone-upload/session").json()["token"]
    monkeypatch.delenv("SEAPP_ALLOW_REMOTE_UPLOAD", raising=False)
    phone = server_client.post(f"/api/phone-upload/{token}", files={"file": ("p.mp4", b"video", "video/mp4")})
    assert phone.status_code == 200
