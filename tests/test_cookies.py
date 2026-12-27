from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from ytm_firefox_cookie_sync.cookies import (
    CookieError,
    extract_cookie_header,
    format_cookie_header,
    snapshot_cookies_db,
    validate_auth_cookies,
)

from tests.conftest import write_cookies_db

AUTH_ROWS = [
    (".youtube.com", "__Secure-3PAPISID", "papisid-value"),
    (".youtube.com", "SAPISID", "sapisid-value"),
    (".youtube.com", "SID", "sid-value"),
    (".youtube.com", "LOGIN_INFO", "login-value"),
    ("music.youtube.com", "VISITOR_INFO1_LIVE", "visitor"),
    (".google.com", "NID", "should-not-include"),
]


def test_format_cookie_header_is_single_line_and_sorted() -> None:
    header = format_cookie_header(
        [
            (".youtube.com", "SID", "one"),
            ("music.youtube.com", "SID", "two"),
            (".youtube.com", "SAPISID", "abc"),
        ]
    )
    assert "\n" not in header
    assert header == "SAPISID=abc; SID=two"


def test_validate_auth_cookies_requires_secure_3papisid() -> None:
    with pytest.raises(CookieError, match="__Secure-3PAPISID"):
        validate_auth_cookies("SID=abc; SAPISID=def")


def test_extract_cookie_header_from_profile(profile_dir: Path, tmp_path: Path) -> None:
    write_cookies_db(profile_dir / "cookies.sqlite", AUTH_ROWS)
    extracted = extract_cookie_header(profile_dir, work_dir=tmp_path / "snap")
    assert "__Secure-3PAPISID=papisid-value" in extracted.header
    assert "SAPISID=sapisid-value" in extracted.header
    assert "NID=" not in extracted.header
    assert extracted.cookie_count >= 4


def test_wal_safe_backup_sees_uncheckpointed_cookies(profile_dir: Path, tmp_path: Path) -> None:
    db_path = profile_dir / "cookies.sqlite"
    live = write_cookies_db(db_path, AUTH_ROWS, wal=True)
    assert live is not None
    live.execute(
        "INSERT INTO moz_cookies (name, value, host, path, expiry, lastAccessed, creationTime, isSecure, isHttpOnly) "
        "VALUES ('HSID', 'wal-value', '.youtube.com', '/', 0, 0, 0, 1, 1)"
    )
    live.commit()
    wal_path = Path(str(db_path) + "-wal")
    assert wal_path.exists()

    snapshot = snapshot_cookies_db(profile_dir, work_dir=tmp_path / "wal-snap")
    conn = sqlite3.connect(snapshot)
    try:
        names = {row[0] for row in conn.execute("SELECT name FROM moz_cookies")}
    finally:
        conn.close()
        live.close()
    assert "HSID" in names
    assert "__Secure-3PAPISID" in names


def test_copy_fallback_includes_wal_sidecar(profile_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = profile_dir / "cookies.sqlite"
    live = write_cookies_db(db_path, AUTH_ROWS, wal=True)
    assert live is not None

    def boom(*_args, **_kwargs):
        raise sqlite3.OperationalError("backup unavailable")

    monkeypatch.setattr("ytm_firefox_cookie_sync.cookies.backup_cookies_db", boom)
    snapshot = snapshot_cookies_db(profile_dir, work_dir=tmp_path / "copy-snap")
    extracted = extract_cookie_header(profile_dir, work_dir=tmp_path / "copy-extract")
    live.close()
    assert snapshot.exists()
    assert "SAPISID=sapisid-value" in extracted.header
