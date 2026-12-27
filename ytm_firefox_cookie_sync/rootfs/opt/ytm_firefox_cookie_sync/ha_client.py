"""Home Assistant Core API helpers via the Supervisor proxy."""

from __future__ import annotations

import logging
import os
from typing import Any

import aiohttp

from .redact import redact_obj

LOGGER = logging.getLogger(__name__)

SENSOR_ENTITY = "sensor.ytm_firefox_cookie_sync"
HA_API = os.environ.get("YTM_HA_API", "http://supervisor/core/api")


class HomeAssistantClient:
    def __init__(self, token: str | None = None, session: aiohttp.ClientSession | None = None) -> None:
        self.token = token if token is not None else os.environ.get("SUPERVISOR_TOKEN", "")
        self._session = session
        self._owns_session = session is None

    async def _ensure_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
            self._owns_session = True
        return self._session

    async def close(self) -> None:
        if self._owns_session and self._session and not self._session.closed:
            await self._session.close()

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    async def update_sensor(self, state: str, attributes: dict[str, Any]) -> None:
        if not self.token:
            LOGGER.debug("SUPERVISOR_TOKEN is not set; skipping Home Assistant sensor update")
            return
        payload = {
            "state": state,
            "attributes": {
                "friendly_name": "YTM Firefox Cookie Sync",
                "icon": "mdi:music-note",
                **redact_obj(attributes),
            },
        }
        session = await self._ensure_session()
        url = f"{HA_API}/states/{SENSOR_ENTITY}"
        try:
            async with session.post(url, json=payload, headers=self._headers()) as resp:
                if resp.status >= 400:
                    LOGGER.warning("Failed to update Home Assistant sensor: HTTP %s", resp.status)
        except aiohttp.ClientError as err:
            LOGGER.warning("Failed to update Home Assistant sensor: %s", err)

    async def notify(self, service: str, title: str, message: str) -> None:
        if not service or not self.token:
            return
        domain_service = service.strip()
        if domain_service.startswith("notify."):
            domain_service = domain_service.split(".", 1)[1]
        session = await self._ensure_session()
        url = f"{HA_API}/services/notify/{domain_service}"
        payload = {"title": title, "message": message}
        try:
            async with session.post(url, json=payload, headers=self._headers()) as resp:
                if resp.status >= 400:
                    LOGGER.warning("Failed to send Home Assistant notification: HTTP %s", resp.status)
        except aiohttp.ClientError as err:
            LOGGER.warning("Failed to send Home Assistant notification: %s", err)
