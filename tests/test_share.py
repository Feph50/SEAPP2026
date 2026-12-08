"""
Tests for booth sharing: cutting clips, QR codes and phone uploads with short-lived tokens.
"""

from __future__ import annotations

import shutil
import subprocess
import time

import pytest

from backend.share import ClipError, ClipService, PhoneUploadError, PhoneUploadSessions, is_valid_token, qr_svg

from tests.test_upload_and_context import server_client  # noqa: F401  (fixture)

HAS_FFMPEG = shutil.which("ffmpeg") is not None


def _make_video(path, seconds=4):
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-f", "lavfi", "-i", f"testsrc=size=320x240:rate=25:duration={seconds}",
         "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
         "-c:v", "libx264", "-c:a", "aac", "-shortest", str(path)],
        check=True,
    )


def test_clip_validation(tmp_path):
    (tmp_path / "V.mp4").write_bytes(b"x")
    clips = ClipService(tmp_path, tmp_path / "clips", max_seconds=60)
    with pytest.raises(ClipError):
        clips.create("V", 5000, 5000)
    with pytest.raises(ClipError):
        clips.create("V", -1, 5000)
    with pytest.raises(ClipError):
        clips.create("V", 0, 61_000)
    with pytest.raises(FileNotFoundError):
        clips.create("missing", 0, 5000)


def test_ffmpeg_command_cuts_exact_range(tmp_path):
    clips = ClipService(tmp_path, tmp_path / "clips")
    cmd = clips._ffmpeg_cmd(tmp_path / "V.mp4", tmp_path / "out.mp4", 12_500, 42_500)
    assert cmd[cmd.index("-ss") + 1] == "12.500"
    assert cmd[cmd.index("-t") + 1] == "30.000"
    assert "libx264" in cmd and "+faststart" in cmd


@pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg not installed")
def test_clip_is_cut_cached_and_expires(tmp_path):
    _make_video(tmp_path / "V.mp4")
    clips = ClipService(tmp_path, tmp_path / "clips", ttl_seconds=3600)
    first = clips.create("V", 1000, 3000)
    assert first["filename"] == "V_00m01s-00m03s.mp4"
    assert first["size_bytes"] > 0
    assert clips.create("V", 1000, 3000)["clip_id"] == first["clip_id"]  # same range reuses the file

    meta = clips.get(first["clip_id"])
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", meta["path"]],
        capture_output=True, text=True, check=True,
    )
    assert abs(float(probe.stdout.strip()) - 2.0) < 0.3

    clips.ttl_seconds = 0
    time.sleep(0.01)
    assert clips.get(first["clip_id"]) is None
    assert not list((tmp_path / "clips").glob("*.mp4"))


def test_clip_ids_are_random_tokens(tmp_path):
    clips = ClipService(tmp_path, tmp_path / "clips")
    assert clips.get("../../etc/passwd") is None
    assert not is_valid_token("short")
    assert is_valid_token("abcdefghijklmnopQRST_-12")


def test_phone_sessions_limit_and_expiry():
    sessions = PhoneUploadSessions(ttl_seconds=60, max_uploads=2)
    token = sessions.create()["token"]
    sessions.reserve(token)
    sessions.reserve(token)
    with pytest.raises(PhoneUploadError) as exc:
        sessions.reserve(token)
    assert exc.value.status == 429
    sessions.release(token)  # a failed upload gives the slot back
    sessions.reserve(token)

    with pytest.raises(PhoneUploadError) as exc:
        sessions.reserve("not-a-real-token-at-all")
    assert exc.value.status == 404

    sessions._sessions[token]["expires_at"] = time.time() - 1
    with pytest.raises(PhoneUploadError) as exc:
        sessions.status(token)
    assert exc.value.status == 410


def test_qr_svg_is_inline_svg():
    svg = qr_svg("http://192.168.1.10:9090/mobile_upload.html?t=abc")
    if svg is None:
        pytest.skip("qrcode not installed")
    assert svg.startswith("<svg") and "</svg>" in svg


def test_phone_upload_flow(server_client, monkeypatch):  # noqa: F811
    monkeypatch.setenv("SEAPP_PUBLIC_URL", "http://booth.local:9090")

    # Creating a QR follows the upload rule: booth PC only (TestClient is not a loopback
    # address), or everyone when remote upload is enabled.
    monkeypatch.delenv("SEAPP_ALLOW_REMOTE_UPLOAD", raising=False)
    assert server_client.post("/api/phone-upload/session").status_code == 403
    monkeypatch.setenv("SEAPP_ALLOW_REMOTE_UPLOAD", "1")
    session = server_client.post("/api/phone-upload/session").json()
    assert session["url"] == f"http://booth.local:9090/mobile_upload.html?t={session['token']}"
    token = session["token"]

    res = server_client.post(
        f"/api/phone-upload/{token}",
        files={"file": ("IMG_0001.MOV", b"phone-video", "video/quicktime")},
        data={"asr_lang": "en"},
    )
    assert res.status_code == 200, res.text
    video_id = res.json()["video_id"]
    assert video_id == "IMG_0001"
    status = server_client.get(f"/api/phone-upload/{token}").json()
    assert status["remaining"] == session["max_uploads"] - 1
    assert status["jobs"][0]["video_id"] == video_id
    kwargs = server_client.server.pipeline.process_video.call_args.kwargs
    assert kwargs["asr_lang"] == "en"

    # A rejected file does not use up a slot.
    bad = server_client.post(f"/api/phone-upload/{token}", files={"file": ("notes.txt", b"x", "text/plain")})
    assert bad.status_code == 400
    assert server_client.get(f"/api/phone-upload/{token}").json()["remaining"] == status["remaining"]

    assert server_client.post("/api/phone-upload/wrong-token-1234567", files={"file": ("a.mp4", b"x")}).status_code == 404
    server_client.delete(f"/api/phone-upload/{token}")
    assert server_client.get(f"/api/phone-upload/{token}").status_code == 404


def test_phone_upload_size_limit(server_client, monkeypatch):  # noqa: F811
    monkeypatch.setenv("SEAPP_ALLOW_REMOTE_UPLOAD", "1")
    server_client.server.phone_uploads.max_bytes = 10
    token = server_client.post("/api/phone-upload/session").json()["token"]
    res = server_client.post(f"/api/phone-upload/{token}", files={"file": ("big.mp4", b"x" * 11, "video/mp4")})
    assert res.status_code == 413
    assert server_client.get(f"/api/phone-upload/{token}").json()["remaining"] == 3


def test_clip_routes(server_client, monkeypatch):  # noqa: F811
    server = server_client.server
    assert server_client.post("/api/clips", json={"video_id": "../x", "start_ms": 0, "end_ms": 1000}).status_code == 400
    assert server_client.post("/api/clips", json={"video_id": "V", "start_ms": "a", "end_ms": 1}).status_code == 400
    assert server_client.post("/api/clips", json={"video_id": "nope", "start_ms": 0, "end_ms": 5000}).status_code == 404

    clip_file = server.config.videos_dir / "fake_clip.mp4"
    clip_file.write_bytes(b"clip-bytes")

    def fake_create(video_id, start_ms, end_ms):
        server.clips._clips["abcdefghijklmnopQRST_-12"] = {
            "path": str(clip_file), "filename": "V_00m01s-00m03s.mp4", "duration_ms": 2000,
            "size_bytes": 10, "created": time.time(), "range_key": (video_id, start_ms, end_ms),
        }
        return server.clips.public_info("abcdefghijklmnopQRST_-12")

    monkeypatch.setattr(server.clips, "create", fake_create)
    monkeypatch.setenv("SEAPP_PUBLIC_URL", "http://booth.local:9090")
    data = server_client.post("/api/clips", json={"video_id": "V", "start_ms": 1000, "end_ms": 3000}).json()
    assert data["download_url"] == "/api/clips/abcdefghijklmnopQRST_-12"
    assert data["phone_url"] == "http://booth.local:9090/api/clips/abcdefghijklmnopQRST_-12"

    dl = server_client.get(data["download_url"])
    assert dl.status_code == 200 and dl.content == b"clip-bytes"
    assert 'filename="V_00m01s-00m03s.mp4"' in dl.headers["content-disposition"]
    assert server_client.get("/api/clips/unknownunknownunknown").status_code == 404


@pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg not installed")
def test_clip_range_is_checked_against_video_length(tmp_path):
    _make_video(tmp_path / "V.mp4", seconds=4)
    clips = ClipService(tmp_path, tmp_path / "clips")
    with pytest.raises(ClipError):
        clips.create("V", 10_000, 20_000)  # starts after the 4 s video ends
    clip = clips.create("V", 2000, 30_000)  # runs past the end -> stops at the end
    assert clip["duration_ms"] == 2000
    assert clip["filename"] == "V_00m02s-00m04s.mp4"


def test_public_base_url_uses_tunnel_host(monkeypatch):
    from backend.share import public_base_url

    monkeypatch.delenv("SEAPP_PUBLIC_URL", raising=False)
    tunneled = {"host": "abc.trycloudflare.com", "cf-connecting-ip": "203.0.113.7", "x-forwarded-proto": "https"}
    assert public_base_url(tunneled, 9090) == "https://abc.trycloudflare.com"
    monkeypatch.setenv("SEAPP_PUBLIC_URL", "http://192.168.1.5:9090/")
    assert public_base_url(tunneled, 9090) == "http://192.168.1.5:9090"


def test_public_base_url_lan_without_proxy(monkeypatch):
    from backend import share

    monkeypatch.delenv("SEAPP_PUBLIC_URL", raising=False)
    monkeypatch.setattr(share, "lan_ip", lambda: "192.168.1.9")
    assert share.public_base_url({"host": "localhost:9090"}, 9090) == "http://192.168.1.9:9090"


def test_phone_upload_qr_through_tunnel(server_client, monkeypatch):  # noqa: F811
    """Public demo: a visitor on the tunnel link can create a QR whose link uses the tunnel host."""
    monkeypatch.delenv("SEAPP_PUBLIC_URL", raising=False)
    tunnel = {"host": "demo.trycloudflare.com", "cf-connecting-ip": "203.0.113.7", "x-forwarded-proto": "https"}
    monkeypatch.delenv("SEAPP_ALLOW_REMOTE_UPLOAD", raising=False)
    assert server_client.post("/api/phone-upload/session", headers=tunnel).status_code == 403
    monkeypatch.setenv("SEAPP_ALLOW_REMOTE_UPLOAD", "1")
    session = server_client.post("/api/phone-upload/session", headers=tunnel).json()
    assert session["url"].startswith("https://demo.trycloudflare.com/mobile_upload.html?t=")
    assert server_client.delete(f"/api/phone-upload/{session['token']}", headers=tunnel).status_code == 200
