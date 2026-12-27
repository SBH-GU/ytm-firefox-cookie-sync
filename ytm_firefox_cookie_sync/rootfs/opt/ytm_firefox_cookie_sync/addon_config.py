"""Load Home Assistant add-on options from /data/options.json."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_MA_URL = "http://d5369777-music-assistant:8095"
DEFAULT_PO_TOKEN_URL = "http://127.0.0.1:4416"
INGRESS_PORT = int(os.environ.get("YTM_INGRESS_PORT", "8099"))


def data_dir() -> Path:
    return Path(os.environ.get("YTM_DATA_DIR", "/data"))


def options_path() -> Path:
    return Path(os.environ.get("YTM_OPTIONS_PATH", "/data/options.json"))


def profile_dir() -> Path:
    return Path(os.environ.get("YTM_PROFILE_DIR", str(data_dir() / "firefox-profile")))


def state_path() -> Path:
    return Path(os.environ.get("YTM_STATE_PATH", str(data_dir() / "state.json")))


# Backwards-compatible aliases used by the runtime entry point.
DATA_DIR = data_dir()
PROFILE_DIR = profile_dir()
STATE_PATH = state_path()
OPTIONS_PATH = options_path()


@dataclass
class AddonOptions:
    music_assistant_url: str
    music_assistant_token: str
    provider_instance_id: str
    check_interval_minutes: int
    auto_close_browser_after_sync: bool
    notify_service: str
    log_level: str

    @property
    def resolved_ma_url(self) -> str:
        url = (self.music_assistant_url or "").strip().rstrip("/")
        return url or DEFAULT_MA_URL


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def load_options(path: Path | None = None) -> AddonOptions:
    """Read add-on options, falling back to defaults when the file is absent."""
    options_file = path or options_path()
    raw: dict[str, Any] = {}
    if options_file.is_file():
        raw = json.loads(options_file.read_text(encoding="utf-8"))
    interval = raw.get("check_interval_minutes", 30)
    try:
        interval_i = int(interval)
    except (TypeError, ValueError):
        interval_i = 30
    interval_i = min(1440, max(5, interval_i))
    log_level = str(raw.get("log_level") or "info").lower()
    if log_level not in {"debug", "info", "warning", "error"}:
        log_level = "info"
    return AddonOptions(
        music_assistant_url=str(raw.get("music_assistant_url") or "").strip(),
        music_assistant_token=str(raw.get("music_assistant_token") or "").strip(),
        provider_instance_id=str(raw.get("provider_instance_id") or "").strip(),
        check_interval_minutes=interval_i,
        auto_close_browser_after_sync=_as_bool(
            raw.get("auto_close_browser_after_sync"), True
        ),
        notify_service=str(raw.get("notify_service") or "").strip(),
        log_level=log_level,
    )
