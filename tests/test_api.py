from __future__ import annotations

import json
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer
from ytm_firefox_cookie_sync.browser import BrowserManager
from ytm_firefox_cookie_sync.server import create_app

from tests.conftest import write_cookies_db

AUTH_ROWS = [
    (".youtube.com", "__Secure-3PAPISID", "papisid-value"),
    (".youtube.com", "SAPISID", "sapisid-value"),
    (".youtube.com", "SID", "sid-value"),
]


class DummyHealth:
    def __init__(self) -> None:
        self.latest = {
            "music_assistant_connected": True,
            "provider": {
                "status": "loaded",
                "healthy": True,
                "needs_login": False,
                "instance_id": "ytmusic--1",
            },
            "sensor_state": "ok",
            "error": None,
        }

    async def check_now(self):
        return self.latest


@pytest.fixture
async def client(tmp_path: Path, options_file: Path, monkeypatch: pytest.MonkeyPatch):
    profile = tmp_path / "firefox-profile"
    profile.mkdir()
    write_cookies_db(profile / "cookies.sqlite", AUTH_ROWS)
    browser = BrowserManager(profile)
    app = create_app(browser=browser, health=DummyHealth(), profile_dir=profile)
    server = TestServer(app)
    client = TestClient(server)
    await client.start_server()
    try:
        yield client
    finally:
        await client.close()


async def test_status_route_never_returns_cookies(client: TestClient) -> None:
    response = await client.get("/api/status")
    assert response.status == 200
    payload = await response.json()
    dumped = json.dumps(payload)
    assert "papisid-value" not in dumped
    assert payload["firefox_running"] is False
    assert payload["provider"]["status"] == "loaded"


async def test_healthcheck_route(client: TestClient) -> None:
    response = await client.get("/health")
    assert response.status == 200
    assert (await response.json())["ok"] is True


async def test_index_route(client: TestClient) -> None:
    response = await client.get("/")
    assert response.status == 200
    text = await response.text()
    assert "Start Firefox" in text
    assert "Sync Cookies" in text
    assert "Stop Firefox" in text


async def test_sync_requires_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    options = tmp_path / "options.json"
    options.write_text(json.dumps({"music_assistant_token": ""}), encoding="utf-8")
    monkeypatch.setenv("YTM_OPTIONS_PATH", str(options))
    monkeypatch.setenv("YTM_STATE_PATH", str(tmp_path / "state.json"))
    profile = tmp_path / "firefox-profile"
    profile.mkdir()
    app = create_app(browser=BrowserManager(profile), health=DummyHealth(), profile_dir=profile)
    client = TestClient(TestServer(app))
    await client.start_server()
    try:
        response = await client.post("/api/sync")
        assert response.status == 400
        payload = await response.json()
        assert "token" in payload["error"].lower()
        status = await client.get("/api/status")
        assert (await status.json())["firefox_running"] is False
    finally:
        await client.close()


async def test_sync_route_updates_music_assistant(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, str] = {}

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def update_ytmusic_cookie(self, cookie_header: str, instance_id: str = ""):
            captured["cookie"] = cookie_header
            captured["instance_id"] = instance_id
            return {"instance_id": "ytmusic--1"}

        async def close(self) -> None:
            return None

    monkeypatch.setattr("ytm_firefox_cookie_sync.server.MusicAssistantClient", FakeClient)
    response = await client.post("/api/sync")
    assert response.status == 200
    payload = await response.json()
    dumped = json.dumps(payload)
    assert payload["ok"] is True
    assert payload["cookie_count"] >= 3
    assert "papisid-value" not in dumped
    assert "__Secure-3PAPISID=papisid-value" in captured["cookie"]
