"""Small thumbnails for result grids, full keyframes elsewhere, gzip for text only."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image
from starlette.testclient import TestClient

from backend.config import AppConfig
from backend.server import THUMBNAIL_WIDTH, AppServer


@pytest.fixture
def tmp_client(tmp_path: Path):
    frontend = tmp_path / "frontend"
    frontend.mkdir()
    (frontend / "index.html").write_text("<html>" + "x" * 4000 + "</html>", encoding="utf-8")
    (frontend / "app.js").write_text("// " + "y" * 4000, encoding="utf-8")
    config = AppConfig(project_root=tmp_path)
    kf_dir = config.keyframes_dir / "L99_V001"
    kf_dir.mkdir(parents=True)
    Image.new("RGB", (1280, 720), (200, 30, 30)).save(kf_dir / "001.jpg", quality=95)
    (config.videos_dir / "L99_V001.mp4").write_bytes(b"\x00" * 50_000)

    with patch("backend.server.MilvusManager") as MockMilvus, \
         patch("backend.server.MetaClipEmbedder"), \
         patch("backend.server.PPOCREngine"), \
         patch("backend.server.ChunkFormerASR"), \
         patch("backend.server.KeyframeExtractor"), \
         patch.object(AppServer, "_load_frame_cache"):
        MockMilvus.return_value = MagicMock()
        server = AppServer(config)
        with TestClient(server.app) as client:
            yield client, config


def test_thumbnail_is_small_and_cached_on_disk(tmp_client):
    client, config = tmp_client
    res = client.get("/thumbnail/L99_V001_1")
    assert res.status_code == 200
    assert "immutable" in res.headers["cache-control"]
    with Image.open(config.thumbs_dir / "L99_V001" / "001.jpg") as thumb:
        assert thumb.size == (THUMBNAIL_WIDTH, 270)
    assert len(res.content) < (config.keyframes_dir / "L99_V001" / "001.jpg").stat().st_size


def test_keyframe_route_serves_full_image(tmp_client):
    client, config = tmp_client
    res = client.get("/keyframe/L99_V001_1")
    assert res.status_code == 200
    assert res.content == (config.keyframes_dir / "L99_V001" / "001.jpg").read_bytes()


def test_missing_keyframe_is_404(tmp_client):
    client, _ = tmp_client
    assert client.get("/thumbnail/L99_V001_7").status_code == 404
    assert client.get("/thumbnail/bad..id_1").status_code == 404


def test_text_is_gzipped_but_video_is_not(tmp_client):
    client, _ = tmp_client
    gz = {"Accept-Encoding": "gzip"}
    assert client.get("/app.js", headers=gz).headers.get("content-encoding") == "gzip"
    video = client.get("/videos/L99_V001.mp4", headers={**gz, "Range": "bytes=0-99"})
    assert video.status_code == 206
    assert "content-encoding" not in video.headers
    assert len(video.content) == 100


def test_keyframe_written_after_first_lookup_is_found(tmp_client):
    """A video still being ingested is looked up before its keyframes exist; they must show up later."""
    client, config = tmp_client
    assert client.get("/thumbnail/L98_V002_1").status_code == 404  # folder not there yet
    kf_dir = config.keyframes_dir / "L98_V002"
    kf_dir.mkdir(parents=True)
    assert client.get("/keyframe/L98_V002_1").status_code == 404  # empty folder gets cached
    Image.new("RGB", (640, 360), (30, 30, 200)).save(kf_dir / "k_00001.jpg")
    assert client.get("/keyframe/L98_V002_1").status_code == 200
    assert client.get("/thumbnail/L98_V002_1").status_code == 200
