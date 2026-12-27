"""Music Assistant HTTP/WebSocket API client for YouTube Music cookie reconfigure."""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any, Self
from urllib.parse import urlparse, urlunparse

import aiohttp

from .addon_config import DEFAULT_PO_TOKEN_URL
from .redact import redact_obj, redact_text

LOGGER = logging.getLogger(__name__)

YTM_DOMAIN = "ytmusic"
PRESERVE_SETUP_KEYS = ("username", "po_token_server_url")


class MusicAssistantError(Exception):
    """Raised when Music Assistant cannot be reached or rejects a command."""


def _ws_url(http_url: str) -> str:
    parsed = urlparse(http_url)
    scheme = "wss" if parsed.scheme == "https" else "ws"
    path = parsed.path.rstrip("/") + "/ws"
    return urlunparse((scheme, parsed.netloc, path, "", "", ""))


class MusicAssistantClient:
    """Talk to Music Assistant 2.10/2.11 using the official command API."""

    def __init__(
        self,
        base_url: str,
        token: str,
        session: aiohttp.ClientSession | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self._session = session
        self._owns_session = session is None
        self.timeout = aiohttp.ClientTimeout(total=timeout)

    async def __aenter__(self) -> Self:
        await self._ensure_session()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()

    async def _ensure_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=self.timeout)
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

    async def info(self) -> dict[str, Any]:
        session = await self._ensure_session()
        try:
            async with session.get(f"{self.base_url}/info") as resp:
                if resp.status >= 400:
                    raise MusicAssistantError(
                        f"Music Assistant /info returned HTTP {resp.status}"
                    )
                data = await resp.json(content_type=None)
        except aiohttp.ClientError as err:
            raise MusicAssistantError(f"Music Assistant is unreachable: {err}") from err
        if not isinstance(data, dict):
            raise MusicAssistantError("Music Assistant /info returned an unexpected payload")
        return data

    async def command(self, command: str, args: dict[str, Any] | None = None) -> Any:
        """Send a command over HTTP /api, falling back to WebSocket /ws."""
        try:
            return await self._command_http(command, args or {})
        except MusicAssistantError as http_err:
            LOGGER.debug("HTTP API command %s failed (%s); trying WebSocket", command, http_err)
            try:
                return await self._command_ws(command, args or {})
            except MusicAssistantError:
                raise http_err

    async def _command_http(self, command: str, args: dict[str, Any]) -> Any:
        session = await self._ensure_session()
        payload = {
            "message_id": uuid.uuid4().hex,
            "command": command,
            "args": args,
        }
        try:
            async with session.post(
                f"{self.base_url}/api", json=payload, headers=self._headers()
            ) as resp:
                body = await resp.json(content_type=None)
                return self._unwrap_result(command, resp.status, body)
        except aiohttp.ClientError as err:
            raise MusicAssistantError(f"Music Assistant HTTP API failed: {err}") from err
        except ValueError as err:
            raise MusicAssistantError("Music Assistant HTTP API returned invalid JSON") from err

    async def _command_ws(self, command: str, args: dict[str, Any]) -> Any:
        session = await self._ensure_session()
        message_id = uuid.uuid4().hex
        try:
            async with session.ws_connect(
                _ws_url(self.base_url), headers=self._headers()
            ) as ws:
                await ws.send_json(
                    {"message_id": "auth", "command": "auth", "args": {"token": self.token}}
                )
                await self._wait_ws_result(ws, "auth")
                await ws.send_json(
                    {"message_id": message_id, "command": command, "args": args}
                )
                return await self._wait_ws_result(ws, message_id)
        except aiohttp.ClientError as err:
            raise MusicAssistantError(f"Music Assistant WebSocket API failed: {err}") from err

    async def _wait_ws_result(self, ws: aiohttp.ClientWebSocketResponse, message_id: str) -> Any:
        deadline = asyncio.get_event_loop().time() + self.timeout.total
        while True:
            remaining = deadline - asyncio.get_event_loop().time()
            if remaining <= 0:
                raise MusicAssistantError("Timed out waiting for Music Assistant WebSocket reply")
            msg = await asyncio.wait_for(ws.receive(), timeout=remaining)
            if msg.type in {aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR}:
                raise MusicAssistantError("Music Assistant WebSocket closed unexpectedly")
            if msg.type != aiohttp.WSMsgType.TEXT:
                continue
            data = msg.json()
            if not isinstance(data, dict):
                continue
            if data.get("message_id") != message_id:
                continue
            if "error_code" in data:
                details = data.get("details") or data.get("error_code")
                raise MusicAssistantError(redact_text(f"{details}"))
            return data.get("result", data)

    def _unwrap_result(self, command: str, status: int, body: Any) -> Any:
        if isinstance(body, dict) and "error_code" in body:
            details = body.get("details") or body.get("error_code")
            raise MusicAssistantError(redact_text(f"{command} failed: {details}"))
        if status >= 400:
            raise MusicAssistantError(f"{command} failed with HTTP {status}")
        if isinstance(body, dict) and "result" in body and "message_id" in body:
            return body["result"]
        return body

    async def list_ytmusic_providers(self) -> list[dict[str, Any]]:
        result = await self.command(
            "config/providers",
            {
                "provider_domain": YTM_DOMAIN,
                "include_unavailable": True,
            },
        )
        if not isinstance(result, list):
            raise MusicAssistantError("Music Assistant did not return a provider list")
        providers = [item for item in result if isinstance(item, dict)]
        return [item for item in providers if item.get("domain") == YTM_DOMAIN] or providers

    async def get_provider(self, instance_id: str) -> dict[str, Any]:
        result = await self.command(
            "config/providers/get",
            {"instance_id": instance_id, "include_unavailable": True},
        )
        if not isinstance(result, dict):
            raise MusicAssistantError("Music Assistant did not return provider config")
        return result

    async def resolve_provider(self, instance_id: str = "") -> dict[str, Any]:
        if instance_id:
            return await self.get_provider(instance_id)
        providers = await self.list_ytmusic_providers()
        enabled = [p for p in providers if p.get("enabled", True)]
        chosen = (enabled or providers)
        if not chosen:
            raise MusicAssistantError(
                "No YouTube Music provider is configured in Music Assistant"
            )
        if len(chosen) > 1:
            LOGGER.info(
                "Multiple ytmusic providers found; using %s",
                chosen[0].get("instance_id"),
            )
        return chosen[0]

    def provider_health(self, provider: dict[str, Any]) -> dict[str, Any]:
        status = str(provider.get("status") or "unknown")
        last_error = provider.get("last_error")
        error_message = None
        if isinstance(last_error, dict):
            error_message = last_error.get("message")
        elif isinstance(last_error, str):
            error_message = last_error
        needs_login = status == "auth_required" or _looks_like_auth_error(error_message)
        healthy = status == "loaded" and not needs_login
        return {
            "instance_id": provider.get("instance_id"),
            "name": provider.get("name") or provider.get("default_name") or "YouTube Music",
            "enabled": bool(provider.get("enabled", True)),
            "status": status,
            "healthy": healthy,
            "needs_login": needs_login,
            "last_error": redact_text(error_message) if error_message else None,
        }

    async def update_ytmusic_cookie(
        self, cookie_header: str, instance_id: str = ""
    ) -> dict[str, Any]:
        """
        Reconfigure the ytmusic provider with a fresh cookie.

        Music Assistant 2.10 and 2.11 store username, cookie, and po_token_server_url
        in encrypted setup_data. The official flow is:
          config/providers/reconfigure -> config/flows/submit
        Existing username and PO token URL are copied from the prefilled form so
        they are never cleared.
        """
        provider = await self.resolve_provider(instance_id)
        resolved_id = str(provider.get("instance_id") or "")
        if not resolved_id:
            raise MusicAssistantError("YouTube Music provider instance_id is missing")

        flow_id: str | None = None
        try:
            step = await self.command(
                "config/providers/reconfigure", {"instance_id": resolved_id}
            )
            step = await self._ensure_form_step(step)
            flow_id = str(step.get("flow_id") or "")
            values = self._preserved_setup_values(step)
            values["cookie"] = cookie_header
            LOGGER.info(
                "Submitting YouTube Music reconfigure for instance %s (preserving %s)",
                resolved_id,
                ", ".join(k for k in PRESERVE_SETUP_KEYS if values.get(k)),
            )
            next_step = await self.command(
                "config/flows/submit",
                {"flow_id": flow_id, "values": values},
            )
            finished = await self._wait_for_finish(flow_id, next_step)
            LOGGER.info("Music Assistant accepted the YouTube Music cookie update")
            return {
                "instance_id": resolved_id,
                "flow_result": redact_obj(finished.get("result") or {}),
            }
        except Exception:
            if flow_id:
                try:
                    await self.command("config/flows/abort", {"flow_id": flow_id})
                except MusicAssistantError:
                    LOGGER.debug("Could not abort Music Assistant setup flow")
            raise

    def _preserved_setup_values(self, step: dict[str, Any]) -> dict[str, Any]:
        values: dict[str, Any] = {}
        entries = step.get("entries") or []
        if not isinstance(entries, list):
            raise MusicAssistantError("Music Assistant reconfigure form is missing entries")
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            key = entry.get("key")
            if not key or key == "cookie":
                continue
            value = entry.get("value")
            if value in (None, ""):
                value = entry.get("default_value")
            if value not in (None, ""):
                values[str(key)] = value
        username = str(values.get("username") or "").strip()
        if not username:
            raise MusicAssistantError(
                "Existing YouTube Music username could not be read from the "
                "reconfigure form; refusing to overwrite provider setup."
            )
        if not str(values.get("po_token_server_url") or "").strip():
            values["po_token_server_url"] = DEFAULT_PO_TOKEN_URL
        return values

    async def _ensure_form_step(self, step: Any) -> dict[str, Any]:
        if not isinstance(step, dict):
            raise MusicAssistantError("Music Assistant reconfigure returned an unexpected step")
        step_type = str(step.get("type") or "")
        if step_type == "abort":
            reason = step.get("reason") or "aborted"
            raise MusicAssistantError(f"Music Assistant reconfigure aborted: {reason}")
        if step_type == "form":
            return step
        flow_id = step.get("flow_id")
        if flow_id and step_type == "progress":
            return await self._poll_until_form(str(flow_id))
        raise MusicAssistantError(
            f"Music Assistant reconfigure returned unexpected step type {step_type or 'unknown'}"
        )

    async def _poll_until_form(self, flow_id: str) -> dict[str, Any]:
        for _ in range(30):
            step = await self.command("config/flows/get", {"flow_id": flow_id})
            if isinstance(step, dict) and step.get("type") == "form":
                return step
            if isinstance(step, dict) and step.get("type") in {"abort", "finish"}:
                raise MusicAssistantError(
                    f"Music Assistant flow ended before the cookie form ({step.get('type')})"
                )
            await asyncio.sleep(0.5)
        raise MusicAssistantError("Timed out waiting for the Music Assistant cookie form")

    async def _wait_for_finish(self, flow_id: str, step: Any) -> dict[str, Any]:
        current = step if isinstance(step, dict) else {}
        for _ in range(60):
            step_type = str(current.get("type") or "")
            if step_type == "finish":
                return current
            if step_type == "abort":
                reason = current.get("reason") or "aborted"
                raise MusicAssistantError(f"Music Assistant cookie update aborted: {reason}")
            if step_type == "form":
                errors = current.get("errors") or {}
                detail = errors.get("base") or errors or "form rejected the cookie"
                raise MusicAssistantError(
                    redact_text(f"Music Assistant rejected the cookie update: {detail}")
                )
            await asyncio.sleep(1)
            current = await self.command("config/flows/get", {"flow_id": flow_id})
            if not isinstance(current, dict):
                current = {}
        raise MusicAssistantError("Timed out waiting for Music Assistant to reload YouTube Music")


def _looks_like_auth_error(message: str | None) -> bool:
    if not message:
        return False
    text = message.lower()
    needles = (
        "cookie",
        "sign in",
        "signed out",
        "login",
        "reconfigure",
        "session is no longer valid",
        "unauthorized",
        "401",
    )
    return any(needle in text for needle in needles)
