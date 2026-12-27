from __future__ import annotations

from typing import Any

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from ytm_firefox_cookie_sync.ma_client import MusicAssistantClient, MusicAssistantError

COOKIE = "__Secure-3PAPISID=new-cookie; SAPISID=sap; SID=sid"


class FakeMA:
    def __init__(self) -> None:
        self.submitted: dict[str, Any] | None = None
        self.aborted = False
        self.provider = {
            "domain": "ytmusic",
            "instance_id": "ytmusic--1",
            "enabled": True,
            "name": "YouTube Music",
            "status": "auth_required",
            "last_error": {"message": "Please reconfigure this provider with a fresh cookie"},
        }

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_get("/info", self.info)
        app.router.add_post("/api", self.api)
        return app

    async def info(self, request: web.Request) -> web.Response:
        return web.json_response({"server_id": "srv-1", "server_version": "2.11.0"})

    async def api(self, request: web.Request) -> web.Response:
        payload = await request.json()
        command = payload["command"]
        args = payload.get("args") or {}
        if command == "config/providers":
            return web.json_response([self.provider])
        if command == "config/providers/get":
            return web.json_response(self.provider)
        if command == "config/providers/reconfigure":
            return web.json_response(
                {
                    "flow_id": "flow-1",
                    "step_id": "user",
                    "type": "form",
                    "entries": [
                        {"key": "username", "value": "brand-or-user", "type": "string"},
                        {"key": "cookie", "value": None, "type": "secure_string"},
                        {
                            "key": "po_token_server_url",
                            "value": "http://192.0.2.10:4416",
                            "type": "string",
                        },
                    ],
                }
            )
        if command == "config/flows/submit":
            self.submitted = args.get("values")
            return web.json_response(
                {
                    "flow_id": "flow-1",
                    "step_id": "finish",
                    "type": "finish",
                    "result": {"instance_id": "ytmusic--1"},
                }
            )
        if command == "config/flows/abort":
            self.aborted = True
            return web.json_response(None)
        return web.json_response({"error_code": 1, "details": f"unknown {command}"}, status=400)


@pytest.fixture
async def ma_server():
    fake = FakeMA()
    server = TestServer(fake.app())
    await server.start_server()
    try:
        yield fake, server
    finally:
        await server.close()


async def test_reconfigure_preserves_username_and_po_token(ma_server) -> None:
    fake, server = ma_server
    client = MusicAssistantClient(str(server.make_url("")).rstrip("/"), "token")
    try:
        result = await client.update_ytmusic_cookie(COOKIE)
    finally:
        await client.close()
    assert result["instance_id"] == "ytmusic--1"
    assert fake.submitted is not None
    assert fake.submitted["username"] == "brand-or-user"
    assert fake.submitted["po_token_server_url"] == "http://192.0.2.10:4416"
    assert fake.submitted["cookie"] == COOKIE


async def test_reconfigure_refuses_to_clear_missing_username(ma_server) -> None:
    fake, _server = ma_server

    original = fake.api

    async def api_without_username(request: web.Request) -> web.Response:
        payload = await request.json()
        if payload["command"] == "config/providers/reconfigure":
            return web.json_response(
                {
                    "flow_id": "flow-1",
                    "step_id": "user",
                    "type": "form",
                    "entries": [
                        {"key": "username", "value": "", "type": "string"},
                        {"key": "cookie", "value": None, "type": "secure_string"},
                        {"key": "po_token_server_url", "value": "http://127.0.0.1:4416"},
                    ],
                }
            )
        # Re-inject the already-read payload by calling a small dispatcher.
        command = payload["command"]
        if command == "config/providers":
            return web.json_response([fake.provider])
        if command == "config/flows/abort":
            fake.aborted = True
            return web.json_response(None)
        return await original(request)

    fake.api = api_without_username  # type: ignore[method-assign]
    # The running app still points at the original bound method, so rebuild the server.
    app = web.Application()
    app.router.add_get("/info", fake.info)
    app.router.add_post("/api", api_without_username)
    server2 = TestServer(app)
    await server2.start_server()
    client = MusicAssistantClient(str(server2.make_url("")).rstrip("/"), "token")
    try:
        with pytest.raises(MusicAssistantError, match="username"):
            await client.update_ytmusic_cookie(COOKIE)
        assert fake.submitted is None
        assert fake.aborted is True
    finally:
        await client.close()
        await server2.close()


async def test_provider_health_detects_auth_required(ma_server) -> None:
    fake, server = ma_server
    client = MusicAssistantClient(str(server.make_url("")).rstrip("/"), "token")
    try:
        health = client.provider_health(fake.provider)
    finally:
        await client.close()
    assert health["needs_login"] is True
    assert health["healthy"] is False
