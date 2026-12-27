"""Persistent add-on state that never stores cookie values."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .addon_config import state_path as default_state_path


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


@dataclass
class SyncState:
    last_sync_at: str | None = None
    last_sync_ok: bool | None = None
    last_sync_message: str | None = None
    last_health_at: str | None = None
    last_health_state: str | None = None
    last_provider_status: str | None = None
    last_ma_server_id: str | None = None
    notified_needs_login: bool = False

    def to_public_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_state(path: Path | None = None) -> SyncState:
    resolved = path or default_state_path()
    if not resolved.is_file():
        return SyncState()
    try:
        raw = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return SyncState()
    known = {field: raw.get(field) for field in SyncState().__dict__}
    return SyncState(**known)


def save_state(state: SyncState, path: Path | None = None) -> None:
    resolved = path or default_state_path()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(json.dumps(state.to_public_dict(), indent=2), encoding="utf-8")
