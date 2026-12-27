"""WAL-safe Firefox cookie extraction and Cookie-header formatting."""

from __future__ import annotations

import logging
import shutil
import sqlite3
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

LOGGER = logging.getLogger(__name__)

# Cookies a browser would send to music.youtube.com.
YOUTUBE_HOST_SUFFIXES = (".youtube.com", "youtube.com")

# Music Assistant requires __Secure-3PAPISID. These extras confirm a signed-in session.
REQUIRED_AUTH_COOKIES = ("__Secure-3PAPISID",)
SESSION_AUTH_COOKIES = (
    "SAPISID",
    "__Secure-3PAPISID",
    "__Secure-1PAPISID",
    "SID",
    "__Secure-3PSID",
    "__Secure-1PSID",
    "LOGIN_INFO",
)


class CookieError(Exception):
    """Raised when cookies cannot be read or fail validation."""


@dataclass(frozen=True)
class ExtractedCookies:
    header: str
    names: tuple[str, ...]
    cookie_count: int


def cookies_db_path(profile_dir: Path) -> Path:
    return profile_dir / "cookies.sqlite"


def _copy_sqlite_bundle(src: Path, dest_dir: Path) -> Path:
    """Copy cookies.sqlite plus WAL/SHM sidecars so a live profile is never locked."""
    dest = dest_dir / "cookies.sqlite"
    shutil.copy2(src, dest)
    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(src) + suffix)
        if sidecar.exists():
            shutil.copy2(sidecar, Path(str(dest) + suffix))
    return dest


def backup_cookies_db(src: Path, dest: Path) -> None:
    """Create a consistent snapshot using the SQLite online backup API."""
    source = sqlite3.connect(f"file:{src}?mode=ro", uri=True, timeout=5)
    try:
        target = sqlite3.connect(dest)
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()


def snapshot_cookies_db(profile_dir: Path, work_dir: Path | None = None) -> Path:
    """
    Return a path to a readable cookies.sqlite snapshot.

    Prefer SQLite online backup. If that fails (locked or missing backup support),
    copy cookies.sqlite together with -wal and -shm first.
    """
    src = cookies_db_path(profile_dir)
    if not src.is_file():
        raise CookieError(
            "Firefox cookie database was not found. Start Firefox, sign in to "
            "YouTube Music, then sync again."
        )
    tmp_root = Path(work_dir) if work_dir else Path(tempfile.mkdtemp(prefix="ytm-cookies-"))
    tmp_root.mkdir(parents=True, exist_ok=True)
    snapshot = tmp_root / "cookies-snapshot.sqlite"
    try:
        backup_cookies_db(src, snapshot)
        LOGGER.debug("Created SQLite online backup of Firefox cookies")
        return snapshot
    except sqlite3.Error as err:
        LOGGER.warning("SQLite online backup failed (%s); copying WAL bundle", err)
        copied = _copy_sqlite_bundle(src, tmp_root)
        # Open once so SQLite checkpoints the copied WAL into the snapshot.
        conn = sqlite3.connect(copied)
        try:
            conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
            conn.execute("SELECT name FROM sqlite_master LIMIT 1")
        finally:
            conn.close()
        return copied


def _host_matches_youtube(host: str) -> bool:
    host = (host or "").lstrip(".").lower()
    return host == "youtube.com" or host.endswith(".youtube.com")


def _cookie_not_expired(expiry: int | None, now: int) -> bool:
    if not expiry:
        return True
    # Firefox stores expiry in seconds. Guard against millisecond values.
    if expiry > 10_000_000_000:
        expiry = expiry // 1000
    return expiry > now


def read_youtube_cookies(db_path: Path) -> list[tuple[str, str, str]]:
    """Return (host, name, value) rows for YouTube cookies from a snapshot DB."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=5)
    try:
        conn.row_factory = sqlite3.Row
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        if "moz_cookies" not in tables:
            raise CookieError("Firefox cookie database is missing the moz_cookies table")
        now = int(time.time())
        rows = conn.execute(
            "SELECT host, name, value, expiry FROM moz_cookies"
        ).fetchall()
    finally:
        conn.close()

    selected: list[tuple[str, str, str]] = []
    for row in rows:
        host = str(row["host"] or "")
        name = str(row["name"] or "")
        value = str(row["value"] or "")
        if not name or not _host_matches_youtube(host):
            continue
        if not _cookie_not_expired(row["expiry"], now):
            continue
        selected.append((host, name, value))
    return selected


def _host_specificity(host: str) -> int:
    return len(host.lstrip(".").split("."))


def format_cookie_header(rows: list[tuple[str, str, str]]) -> str:
    """Build a single-line Cookie header, preferring more specific YouTube hosts."""
    chosen: dict[str, tuple[int, str]] = {}
    for host, name, value in rows:
        score = _host_specificity(host)
        previous = chosen.get(name)
        if previous is None or score >= previous[0]:
            chosen[name] = (score, value)
    parts = [f"{name}={chosen[name][1]}" for name in sorted(chosen)]
    return "; ".join(parts)


def parse_cookie_header(header: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for part in header.split(";"):
        item = part.strip()
        if not item or "=" not in item:
            continue
        name, value = item.split("=", 1)
        parsed[name.strip()] = value
    return parsed


def validate_auth_cookies(header: str) -> None:
    """Ensure Music Assistant's required YouTube auth cookies are present."""
    parsed = parse_cookie_header(header)
    missing_required = [name for name in REQUIRED_AUTH_COOKIES if name not in parsed]
    if missing_required:
        raise CookieError(
            "Cookie is missing __Secure-3PAPISID. Sign in to YouTube Music in "
            "Firefox, open a library page, then sync again."
        )
    if not any(name in parsed for name in SESSION_AUTH_COOKIES):
        raise CookieError(
            "Cookie is missing YouTube session cookies (SAPISID / SID). "
            "Sign in to YouTube Music, then sync again."
        )
    if not parsed.get("__Secure-3PAPISID"):
        raise CookieError("Cookie __Secure-3PAPISID is empty")


def extract_cookie_header(profile_dir: Path, work_dir: Path | None = None) -> ExtractedCookies:
    """Extract a validated YouTube Music Cookie header from a Firefox profile."""
    snapshot = snapshot_cookies_db(profile_dir, work_dir=work_dir)
    rows = read_youtube_cookies(snapshot)
    header = format_cookie_header(rows)
    if not header:
        raise CookieError(
            "No YouTube cookies were found in the Firefox profile. "
            "Sign in at music.youtube.com, then sync again."
        )
    validate_auth_cookies(header)
    names = tuple(parse_cookie_header(header))
    LOGGER.info("Extracted %s YouTube cookies for Music Assistant sync", len(names))
    return ExtractedCookies(header=header, names=names, cookie_count=len(names))
