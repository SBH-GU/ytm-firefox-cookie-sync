"""Ingress HTTP API and noVNC reverse proxy."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import aiohttp
from aiohttp import web

from .addon_config import load_options
from .addon_config import profile_dir as default_profile_dir
from .browser import NOVNC_PORT, BrowserError, BrowserManager
from .cookies import CookieError, extract_cookie_header
from .ha_client import HomeAssistantClient
from .health import HealthMonitor
from .ma_client import MusicAssistantClient, MusicAssistantError
from .redact import redact_obj
from .state import load_state, save_state, utc_now

LOGGER = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(
    browser: BrowserManager | None = None,
    health: HealthMonitor | None = None,
    ha: HomeAssistantClient | None = None,
    profile_dir: Path | None = None,
) -> web.Application:
    app = web.Application()
    app["browser"] = browser or BrowserManager(profile_dir or default_profile_dir())
    app["ha"] = ha or HomeAssistantClient()
    app["health"] = health or HealthMonitor(
        app["ha"], firefox_running=lambda: app["browser"].running
    )
    app["profile_dir"] = profile_dir or default_profile_dir()
    app["http"] = None

    app.router.add_get("/", handle_index)
    app.router.add_get("/health", handle_healthcheck)
    app.router.add_get("/api/status", handle_status)
    app.router.add_post("/api/browser/start", handle_browser_start)
    app.router.add_post("/api/browser/stop", handle_browser_stop)
    app.router.add_post("/api/sync", handle_sync)
    app.router.add_post("/api/health/check", handle_health_check)
    # Must be registered before the /novnc/{path:.*} proxy, otherwise the
    # catch-all forwards the WebSocket upgrade to the noVNC static server.
    app.router.add_get("/novnc/websockify", handle_novnc_ws)
    app.router.add_get("/novnc/{path:.*}", handle_novnc_http)
    app.router.add_get("/websockify", handle_novnc_ws)
    app.router.add_static("/static/", STATIC_DIR, show_index=False)

    app.on_startup.append(_on_startup)
    app.on_cleanup.append(_on_cleanup)
    return app


async def _on_startup(app: web.Application) -> None:
    app["http"] = aiohttp.ClientSession()


async def _on_cleanup(app: web.Application) -> None:
    session: aiohttp.ClientSession | None = app.get("http")
    if session and not session.closed:
        await session.close()


def _json(data: dict[str, Any], status: int = 200) -> web.Response:
    return web.json_response(redact_obj(data), status=status)


async def handle_index(request: web.Request) -> web.FileResponse:
    return web.FileResponse(STATIC_DIR / "index.html")


async def handle_healthcheck(request: web.Request) -> web.Response:
    return web.json_response({"ok": True})


async def handle_status(request: web.Request) -> web.Response:
    browser: BrowserManager = request.app["browser"]
    health: HealthMonitor = request.app["health"]
    options = load_options()
    state = load_state()
    latest = health.latest or {}
    payload = {
        "firefox_running": browser.running,
        "browser": browser.status(),
        "music_assistant_configured": bool(options.music_assistant_token),
        "music_assistant_url": options.resolved_ma_url,
        "music_assistant_connected": latest.get("music_assistant_connected", False),
        "provider": latest.get("provider"),
        "health_error": latest.get("error"),
        "sensor_state": latest.get("sensor_state") or state.last_health_state,
        "last_sync_at": state.last_sync_at,
        "last_sync_ok": state.last_sync_ok,
        "last_sync_message": state.last_sync_message,
        "auto_close_browser_after_sync": options.auto_close_browser_after_sync,
    }
    return _json(payload)


async def handle_browser_start(request: web.Request) -> web.Response:
    browser: BrowserManager = request.app["browser"]
    try:
        await browser.start()
    except BrowserError as err:
        LOGGER.error("Failed to start Firefox: %s", err)
        return _json({"ok": False, "error": str(err)}, status=500)
    return _json({"ok": True, "firefox_running": True})


async def handle_browser_stop(request: web.Request) -> web.Response:
    browser: BrowserManager = request.app["browser"]
    await browser.stop(close_firefox=True)
    return _json({"ok": True, "firefox_running": False})


async def handle_health_check(request: web.Request) -> web.Response:
    health: HealthMonitor = request.app["health"]
    result = await health.check_now()
    return _json({"ok": result.get("sensor_state") != "error", **result})


async def handle_sync(request: web.Request) -> web.Response:
    browser: BrowserManager = request.app["browser"]
    health: HealthMonitor = request.app["health"]
    profile_dir: Path = request.app["profile_dir"]
    options = load_options()
    state = load_state()

    # Close Firefox first so cookies are flushed and YouTube cannot rotate them.
    # Do this even when later steps fail, because the button promises to close Firefox.
    if browser.running:
        await browser.stop(close_firefox=True)

    if not options.music_assistant_token:
        return _json(
            {"ok": False, "error": "Configure the Music Assistant token in the add-on options."},
            status=400,
        )

    try:
        extracted = extract_cookie_header(profile_dir)
    except CookieError as err:
        state.last_sync_at = utc_now()
        state.last_sync_ok = False
        state.last_sync_message = str(err)
        save_state(state)
        return _json({"ok": False, "error": str(err)}, status=400)

    client = MusicAssistantClient(options.resolved_ma_url, options.music_assistant_token)
    try:
        result = await client.update_ytmusic_cookie(
            extracted.header, instance_id=options.provider_instance_id
        )
    except MusicAssistantError as err:
        state.last_sync_at = utc_now()
        state.last_sync_ok = False
        state.last_sync_message = str(err)
        save_state(state)
        LOGGER.error("Cookie sync failed: %s", err)
        return _json({"ok": False, "error": str(err)}, status=502)
    finally:
        # Drop the in-memory cookie as soon as the API call finishes.
        extracted = extracted.__class__(header="", names=extracted.names, cookie_count=extracted.cookie_count)
        await client.close()

    state.last_sync_at = utc_now()
    state.last_sync_ok = True
    state.last_sync_message = (
        f"Synced {extracted.cookie_count} YouTube cookies to Music Assistant"
    )
    state.notified_needs_login = False
    save_state(state)

    if not options.auto_close_browser_after_sync and not browser.running:
        # Option disabled: leave the profile intact; browser already closed to flush cookies.
        pass

    health_result = await health.check_now()
    return _json(
        {
            "ok": True,
            "cookie_count": extracted.cookie_count,
            "cookie_names": list(extracted.names),
            "instance_id": result.get("instance_id"),
            "firefox_running": browser.running,
            "health": health_result,
            "message": state.last_sync_message,
        }
    )


async def handle_novnc_http(request: web.Request) -> web.StreamResponse:
    browser: BrowserManager = request.app["browser"]
    if not browser.running:
        return web.Response(status=503, text="Firefox is not running")
    path = request.match_info.get("path") or ""
    query = f"?{request.query_string}" if request.query_string else ""
    target = f"http://127.0.0.1:{NOVNC_PORT}/{path}{query}"
    session: aiohttp.ClientSession = request.app["http"]
    try:
        async with session.get(target) as upstream:
            body = await upstream.read()
            headers = {
                key: value
                for key, value in upstream.headers.items()
                if key.lower() not in {"transfer-encoding", "content-encoding", "content-length"}
            }
            return web.Response(body=body, status=upstream.status, headers=headers)
    except aiohttp.ClientError:
        return web.Response(status=502, text="noVNC is unavailable")


async def handle_novnc_ws(request: web.Request) -> web.WebSocketResponse:
    browser: BrowserManager = request.app["browser"]
    # noVNC normally offers no subprotocol, but some clients send "binary".
    # Only advertise "binary" when the client offered it; replying with a
    # subprotocol the client did not request makes browsers fail the handshake.
    offered = [
        item.strip()
        for item in request.headers.get("Sec-WebSocket-Protocol", "").split(",")
        if item.strip()
    ]
    ws_client = web.WebSocketResponse(
        protocols=("binary",) if "binary" in offered else ()
    )
    await ws_client.prepare(request)
    if not browser.running:
        await ws_client.close(message=b"Firefox is not running")
        return ws_client

    session: aiohttp.ClientSession = request.app["http"]
    try:
        async with session.ws_connect(
            f"http://127.0.0.1:{NOVNC_PORT}/websockify",
            protocols=("binary",),
        ) as ws_upstream:
            await _pump_websockets(ws_client, ws_upstream)
    except aiohttp.ClientError:
        await ws_client.close()
    return ws_client


async def _pump_websockets(
    client: web.WebSocketResponse, upstream: aiohttp.ClientWebSocketResponse
) -> None:
    async def client_to_upstream() -> None:
        async for msg in client:
            if msg.type == aiohttp.WSMsgType.BINARY:
                await upstream.send_bytes(msg.data)
            elif msg.type == aiohttp.WSMsgType.TEXT:
                await upstream.send_str(msg.data)
            elif msg.type in {aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.ERROR}:
                break

    async def upstream_to_client() -> None:
        async for msg in upstream:
            if msg.type == aiohttp.WSMsgType.BINARY:
                await client.send_bytes(msg.data)
            elif msg.type == aiohttp.WSMsgType.TEXT:
                await client.send_str(msg.data)
            elif msg.type in {aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.ERROR}:
                break

    first = asyncio_wait_first(client_to_upstream(), upstream_to_client())
    await first


def asyncio_wait_first(coro_a, coro_b):
    import asyncio

    async def _run():
        task_a = asyncio.create_task(coro_a)
        task_b = asyncio.create_task(coro_b)
        done, pending = await asyncio.wait(
            {task_a, task_b}, return_when=asyncio.FIRST_COMPLETED
        )
        for task in pending:
            task.cancel()
        for task in done:
            if task.exception():
                LOGGER.debug("noVNC proxy task ended: %s", task.exception())

    return _run()
