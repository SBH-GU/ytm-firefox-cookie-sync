"""noVNC WebSocket routes and the noVNC URL built by the web UI."""

from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from ytm_firefox_cookie_sync.browser import BrowserManager
from ytm_firefox_cookie_sync.server import create_app

from tests.test_api import DummyHealth

APP_JS = (
    Path(__file__).resolve().parents[1]
    / "ytm_firefox_cookie_sync"
    / "rootfs"
    / "opt"
    / "ytm_firefox_cookie_sync"
    / "static"
    / "app.js"
)


class FakeBrowser(BrowserManager):
    @property
    def running(self) -> bool:
        return True


async def _fake_websockify(request: web.Request) -> web.WebSocketResponse:
    ws = web.WebSocketResponse(protocols=("binary",))
    await ws.prepare(request)
    await ws.send_bytes(b"RFB 003.008\n")
    async for _ in ws:
        pass
    return ws


@pytest.fixture
async def proxied(tmp_path: Path):
    upstream = web.Application()
    upstream.router.add_get("/websockify", _fake_websockify)
    upstream_server = TestServer(upstream)
    await upstream_server.start_server()
    port = upstream_server.port

    profile = tmp_path / "firefox-profile"
    profile.mkdir()
    app = create_app(browser=FakeBrowser(profile), health=DummyHealth(), profile_dir=profile)
    client = TestClient(TestServer(app))
    await client.start_server()
    patch = pytest.MonkeyPatch()
    patch.setattr("ytm_firefox_cookie_sync.server.NOVNC_PORT", port)
    try:
        yield client
    finally:
        patch.undo()
        await client.close()
        await upstream_server.close()


@pytest.mark.parametrize("route", ["/websockify", "/novnc/websockify"])
@pytest.mark.parametrize("protocol", [None, "binary"])
async def test_novnc_websocket_routes_proxy_rfb_banner(
    proxied: TestClient, route: str, protocol: str | None
) -> None:
    protocols = (protocol,) if protocol else ()
    ws = await proxied.ws_connect(route, protocols=protocols)
    try:
        msg = await asyncio.wait_for(ws.receive(), timeout=5)
        assert msg.data == b"RFB 003.008\n"
        if protocol:
            assert ws.protocol == "binary"
        else:
            assert not ws.protocol
    finally:
        await ws.close()


async def test_novnc_static_proxy_still_handles_other_paths(proxied: TestClient) -> None:
    # Non-WebSocket files under /novnc/ must still reach the proxy route.
    response = await proxied.get("/novnc/websockify/extra")
    assert response.status in {404, 502}


def _run_novnc_url(pathname: str) -> str:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = """
const fs = require("fs");
const src = fs.readFileSync(process.argv[1], "utf8");
const pathname = process.argv[2];
const noop = () => {};
const element = () => ({
  addEventListener: noop,
  classList: { add: noop, remove: noop },
  removeAttribute: noop,
});
global.window = { location: { pathname } };
global.document = { getElementById: element };
global.fetch = () => new Promise(noop);
global.setInterval = noop;
eval(src + "\\nprocess.stdout.write(novncUrl());");
"""
    result = subprocess.run(
        [node, "-e", script, str(APP_JS), pathname],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return result.stdout


def _novnc_socket_path(page_url: str) -> str:
    """Mirror noVNC 1.6 app/ui.js connect() when no host is configured."""
    from urllib.parse import parse_qs, urlparse

    query = parse_qs(urlparse(page_url).query)
    path = query["path"][0]
    return urlparse(page_url.split("?")[0]).path.rsplit("/", 1)[0] + "/" + path if not path.startswith("/") else path


@pytest.mark.parametrize(
    "pathname",
    [
        "/api/hassio_ingress/exampletoken/",
        "/api/hassio_ingress/exampletoken",
        "/",
    ],
)
def test_novnc_url_resolves_to_ingress_novnc_websockify(pathname: str) -> None:
    url = _run_novnc_url(pathname)
    base = pathname.rstrip("/")
    assert url.startswith(f"{base}/novnc/vnc.html?")
    assert "path=websockify" in url
    resolved = _novnc_socket_path(url)
    assert resolved == f"{base}/novnc/websockify"
    assert "hassio_ingress/exampletoken/novnc/api" not in resolved
    json.dumps(url)
