"""Background Music Assistant health monitor."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Any

from .addon_config import AddonOptions, load_options
from .ha_client import HomeAssistantClient
from .ma_client import MusicAssistantClient, MusicAssistantError
from .state import SyncState, load_state, save_state, utc_now

LOGGER = logging.getLogger(__name__)


class HealthMonitor:
    def __init__(
        self,
        ha: HomeAssistantClient,
        firefox_running: Callable[[], bool],
        options_loader: Callable[[], AddonOptions] = load_options,
    ) -> None:
        self.ha = ha
        self.firefox_running = firefox_running
        self.options_loader = options_loader
        self._task: asyncio.Task[None] | None = None
        self._stop = asyncio.Event()
        self.latest: dict[str, Any] = {
            "music_assistant_connected": False,
            "provider": None,
            "sensor_state": "unknown",
        }

    def start(self) -> None:
        if self._task is None:
            self._stop.clear()
            self._task = asyncio.create_task(self._loop(), name="ytm-health-monitor")

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def check_now(self) -> dict[str, Any]:
        options = self.options_loader()
        state = load_state()
        result: dict[str, Any] = {
            "music_assistant_connected": False,
            "music_assistant_url": options.resolved_ma_url,
            "provider": None,
            "sensor_state": "unknown",
            "checked_at": utc_now(),
            "error": None,
        }
        if not options.music_assistant_token:
            result["error"] = "Music Assistant token is not configured"
            result["sensor_state"] = "error"
            await self._publish(result, state, options)
            self.latest = result
            return result

        client = MusicAssistantClient(options.resolved_ma_url, options.music_assistant_token)
        try:
            info = await client.info()
            result["music_assistant_connected"] = True
            result["server_version"] = info.get("server_version")
            server_id = str(info.get("server_id") or "")
            restarted = bool(
                state.last_ma_server_id
                and server_id
                and server_id != state.last_ma_server_id
            )
            if restarted:
                LOGGER.info("Music Assistant restart detected; re-checking ytmusic health")
            provider = await client.resolve_provider(options.provider_instance_id)
            health = client.provider_health(provider)
            result["provider"] = health
            if health["needs_login"]:
                result["sensor_state"] = "needs_login"
            elif health["healthy"]:
                result["sensor_state"] = "ok"
            elif health["status"] in {"loading"}:
                result["sensor_state"] = "loading"
            else:
                result["sensor_state"] = "error"
            state.last_ma_server_id = server_id or state.last_ma_server_id
        except MusicAssistantError as err:
            result["error"] = str(err)
            result["sensor_state"] = "error"
            LOGGER.warning("Health check failed: %s", err)
        finally:
            await client.close()

        state.last_health_at = result["checked_at"]
        state.last_health_state = result["sensor_state"]
        provider = result.get("provider") or {}
        state.last_provider_status = provider.get("status")
        await self._publish(result, state, options)
        save_state(state)
        self.latest = result
        return result

    async def _publish(
        self, result: dict[str, Any], state: SyncState, options: AddonOptions
    ) -> None:
        provider = result.get("provider") or {}
        attributes = {
            "music_assistant_connected": result.get("music_assistant_connected"),
            "provider_status": provider.get("status"),
            "provider_instance_id": provider.get("instance_id"),
            "needs_login": provider.get("needs_login"),
            "last_error": provider.get("last_error") or result.get("error"),
            "last_sync_at": state.last_sync_at,
            "last_sync_ok": state.last_sync_ok,
            "last_sync_message": state.last_sync_message,
            "firefox_running": self.firefox_running(),
            "checked_at": result.get("checked_at"),
        }
        await self.ha.update_sensor(str(result.get("sensor_state") or "unknown"), attributes)

        needs_login = result.get("sensor_state") == "needs_login"
        if needs_login and not state.notified_needs_login and options.notify_service:
            await self.ha.notify(
                options.notify_service,
                "YouTube Music needs a fresh login",
                "Open YTM Firefox Sync in Home Assistant, sign in to YouTube Music, and sync cookies.",
            )
            state.notified_needs_login = True
        elif not needs_login:
            state.notified_needs_login = False

    async def _loop(self) -> None:
        # Check shortly after start, then on the configured interval.
        await asyncio.sleep(2)
        while not self._stop.is_set():
            try:
                await self.check_now()
            except Exception:
                LOGGER.exception("Unexpected health monitor error")
            options = self.options_loader()
            timeout = max(60, options.check_interval_minutes * 60)
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=timeout)
            except TimeoutError:
                continue
