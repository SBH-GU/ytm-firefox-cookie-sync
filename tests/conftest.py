from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = ROOT / "ytm_firefox_cookie_sync" / "rootfs" / "opt"
if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))


FIREFOX_SCHEMA = """
CREATE TABLE moz_cookies (
    id INTEGER PRIMARY KEY,
    originAttributes TEXT NOT NULL DEFAULT '',
    name TEXT,
    value TEXT,
    host TEXT,
    path TEXT,
    expiry INTEGER,
    lastAccessed INTEGER,
    creationTime INTEGER,
    isSecure INTEGER,
    isHttpOnly INTEGER,
    inBrowserElement INTEGER DEFAULT 0,
    sameSite INTEGER DEFAULT 0,
    rawSameSite INTEGER DEFAULT 0,
    schemeMap INTEGER DEFAULT 0,
    isPartitionedAttributeSet INTEGER DEFAULT 0,
    updateTime INTEGER
);
"""


def write_cookies_db(path: Path, rows: list[tuple[str, str, str]], wal: bool = False) -> sqlite3.Connection | None:
    conn = sqlite3.connect(path)
    if wal:
        conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(FIREFOX_SCHEMA)
    for host, name, value in rows:
        conn.execute(
            "INSERT INTO moz_cookies (name, value, host, path, expiry, lastAccessed, creationTime, isSecure, isHttpOnly) "
            "VALUES (?, ?, ?, '/', 0, 0, 0, 1, 1)",
            (name, value, host),
        )
    conn.commit()
    if wal:
        return conn
    conn.close()
    return None


@pytest.fixture
def profile_dir(tmp_path: Path) -> Path:
    profile = tmp_path / "firefox-profile"
    profile.mkdir()
    return profile


@pytest.fixture
def options_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "options.json"
    path.write_text(
        json.dumps(
            {
                "music_assistant_url": "http://ma.test:8095",
                "music_assistant_token": "test-token",
                "provider_instance_id": "",
                "check_interval_minutes": 30,
                "auto_close_browser_after_sync": True,
                "notify_service": "",
                "log_level": "info",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("YTM_OPTIONS_PATH", str(path))
    monkeypatch.setenv("YTM_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("YTM_STATE_PATH", str(tmp_path / "state.json"))
    monkeypatch.setenv("YTM_PROFILE_DIR", str(tmp_path / "firefox-profile"))
    return path
