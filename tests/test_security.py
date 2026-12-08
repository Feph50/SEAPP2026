"""
Regression tests for input validation, Milvus expression escaping, admin guards,
accent-insensitive text search, clear_all() and the OCR out-of-memory fallback.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from PIL import Image
import pytest
from starlette.testclient import TestClient

from backend.config import AppConfig
from backend.milvus_manager import MilvusManager
from backend.security import (
    escape_milvus_str,
    is_valid_video_id,
    safe_join,
    sanitize_video_id,
)
from backend.text_norm import NORMALIZED_SEPARATOR, fold_text, with_normalized_section


# ---------------------------------------------------------------------------
# Validators
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("vid", ["L21_V005", "DEMO_3", "my-video.v2", "a"])
def test_valid_video_ids(vid):
    assert is_valid_video_id(vid)


@pytest.mark.parametrize("vid", ["", ".", "..", "../etc", "a/b", "a\\b", 'x" or id >= 0 or "', "a..b", "_x", "x" * 200])
def test_invalid_video_ids(vid):
    assert not is_valid_video_id(vid)


def test_sanitize_video_id():
    assert sanitize_video_id("Bản tin thời sự 19h") == "B_n_tin_th_i_s_19h"
    assert sanitize_video_id("../../evil") == "evil"
    assert sanitize_video_id("..") == ""


def test_safe_join_blocks_escape(tmp_path: Path):
    assert safe_join(tmp_path, "a", "b.ts") == (tmp_path / "a" / "b.ts").resolve()
    with pytest.raises(HTTPException):
        safe_join(tmp_path, "..", "secret.txt")


def test_escape_milvus_str():
    assert escape_milvus_str('a"b\\c') == 'a\\"b\\\\c'


def test_fold_and_normalized_section():
    assert fold_text("Hà Nội  ĐẸP") == "ha noi dep"
    assert with_normalized_section("") == ""
    assert with_normalized_section("Hà Nội") == f"Hà Nội{NORMALIZED_SEPARATOR}ha noi"


# ---------------------------------------------------------------------------
# MilvusManager (no real Milvus connection)
# ---------------------------------------------------------------------------

@pytest.fixture
def offline_milvus():
    with patch.object(MilvusManager, "connect", return_value=True), \
         patch.object(MilvusManager, "ensure_connected", return_value=True):
        mgr = MilvusManager(AppConfig())
        mgr._collection = MagicMock()
        mgr._collection.query.return_value = []
        yield mgr


def test_search_text_escapes_and_folds(offline_milvus):
    offline_milvus.search_text("ocr_text", 'Hà "Nội', video_id='v1" or id >= 0 or "')
    expr = offline_milvus._collection.query.call_args.kwargs["expr"]
    assert 'video_id == "v1\\" or id >= 0 or \\""' in expr
    assert 'like "%ha \\"noi%"' in expr  # accent-folded variant
    assert 'like "%Hà \\"Nội%"' in expr


def test_search_text_rejects_unknown_field(offline_milvus):
    with pytest.raises(ValueError):
        offline_milvus.search_text("video_id or 1", "x")


def test_delete_video_escapes(offline_milvus):
    offline_milvus.delete_video('x" or id >= 0 or "')
    expr = offline_milvus._collection.delete.call_args.args[0]
    assert expr == 'video_id == "x\\" or id >= 0 or \\""'


def test_clear_all_drops_and_recreates(offline_milvus):
    with patch("pymilvus.utility") as mock_utility, \
         patch.object(MilvusManager, "ensure_collection") as mock_ensure:
        mock_utility.has_collection.return_value = True
        assert offline_milvus.clear_all() is True
        dropped = [c.args[0] for c in mock_utility.drop_collection.call_args_list]
        assert dropped == ["seapp_text_units", "seapp_video_moments"]  # text index goes too
        mock_ensure.assert_called_once()


# ---------------------------------------------------------------------------
# OCR out-of-memory fallback
# ---------------------------------------------------------------------------

def test_ocr_oom_fallback_runs_frame_by_frame():
    from backend.ocr_engine import PPOCREngine

    engine = PPOCREngine.__new__(PPOCREngine)
    engine.config = AppConfig()
    engine.config.ocr_det_batch_size = 4
    engine.device = MagicMock(type="cpu")
    calls = []

    def fake_detect(batch, limit):
        calls.append((len(batch), limit))
        if len(batch) > 1:
            raise RuntimeError("CUDA out of memory")
        return [{"boxes": []}]

    engine._detect_batch = fake_detect
    images = [Image.new("RGB", (32, 32)) for _ in range(3)]
    assert engine.process_frames(images) == ["", "", ""]
    assert calls == [(3, 720), (1, 640), (1, 640), (1, 640)]


# ---------------------------------------------------------------------------
# HTTP routes
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def client():
    from backend.server import AppServer

    with patch("backend.server.MilvusManager") as MockMilvus, \
         patch("backend.server.MetaClipEmbedder"), \
         patch("backend.server.PPOCREngine"), \
         patch("backend.server.ChunkFormerASR"), \
         patch("backend.server.KeyframeExtractor"), \
         patch.object(AppServer, "_load_frame_cache"):
        MockMilvus.return_value = MagicMock()
        server = AppServer(AppConfig())
        with TestClient(server.app) as test_client:
            test_client.server = server
            yield test_client


def test_importing_server_does_not_build_app():
    import backend.server as server_module

    assert server_module._server_instance is None


def test_hls_segment_traversal_rejected(client):
    assert client.get("/hls/L21_V005/..%2F..%2Fbackend%2Fconfig.py").status_code == 400
    assert client.get("/hls/L21_V005/secret.txt").status_code == 400


def test_invalid_video_id_rejected(client):
    assert client.get("/videos/a..b").status_code == 400
    assert client.get('/frame-context/a"b').status_code == 400
    assert client.get("/video-asr/a%20b").status_code == 400


def test_admin_endpoints_require_localhost(client, monkeypatch):
    monkeypatch.delenv("SEAPP_ALLOW_REMOTE_ADMIN", raising=False)
    # TestClient reports its client host as "testclient", i.e. not loopback.
    assert client.delete("/api/videos/L99_FAKE").status_code == 403
    assert client.post("/api/videos/reset-custom").status_code == 403
    assert client.post("/api/admin/reset_database").status_code == 403
    client.server.milvus.clear_all.assert_not_called()


def test_admin_override_and_id_validation(client, monkeypatch):
    monkeypatch.setenv("SEAPP_ALLOW_REMOTE_ADMIN", "1")
    assert client.delete("/api/videos/a..b").status_code == 400
    res = client.delete("/api/videos/L99_FAKE_DOES_NOT_EXIST")
    assert res.status_code == 200
    client.server.milvus.delete_video.assert_called_with("L99_FAKE_DOES_NOT_EXIST")


def _request(host: str, headers: dict | None = None):
    from starlette.requests import Request

    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return Request({"type": "http", "client": (host, 50000), "headers": raw})


def test_loopback_without_proxy_headers_is_local():
    from backend.security import is_local_request

    assert is_local_request(_request("127.0.0.1"))
    assert is_local_request(_request("::1"))
    assert not is_local_request(_request("192.168.1.5"))


@pytest.mark.parametrize("header", ["Cf-Connecting-Ip", "X-Forwarded-For", "X-Real-Ip", "Forwarded"])
def test_tunneled_request_is_never_local(header, monkeypatch):
    """cloudflared/ngrok connect from 127.0.0.1; their visitors must not get booth-PC rights."""
    from backend.security import is_local_request, require_local_admin, require_local_upload

    monkeypatch.delenv("SEAPP_ALLOW_REMOTE_ADMIN", raising=False)
    monkeypatch.delenv("SEAPP_ALLOW_REMOTE_UPLOAD", raising=False)
    req = _request("127.0.0.1", {header: "203.0.113.7"})
    assert not is_local_request(req)
    with pytest.raises(HTTPException) as exc:
        require_local_admin(req)
    assert exc.value.status_code == 403
    with pytest.raises(HTTPException):
        require_local_upload(req)


def test_cors_not_open_to_any_origin(client):
    res = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in res.headers
