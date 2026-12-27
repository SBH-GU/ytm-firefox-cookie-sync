#!/usr/bin/env python3
"""Bump the add-on patch version so HAOS Auto-update can detect weekly rebuilds."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "ytm_firefox_cookie_sync" / "config.yaml"
CHANGELOG = ROOT / "ytm_firefox_cookie_sync" / "CHANGELOG.md"
VERSION_RE = re.compile(r'^version:\s*"([^"]+)"\s*$', re.MULTILINE)


def bump(version: str) -> str:
    parts = version.split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        raise SystemExit(f"Unsupported version format: {version}")
    major, minor, patch = (int(part) for part in parts)
    return f"{major}.{minor}.{patch + 1}"


def main() -> int:
    text = CONFIG.read_text(encoding="utf-8")
    match = VERSION_RE.search(text)
    if not match:
        raise SystemExit("config.yaml is missing a quoted version field")
    current = match.group(1)
    nxt = bump(current)
    CONFIG.write_text(VERSION_RE.sub(f'version: "{nxt}"', text, count=1), encoding="utf-8")

    changelog = CHANGELOG.read_text(encoding="utf-8")
    entry = (
        f"## {nxt}\n\n"
        "- Weekly rebuild with current Alpine, Firefox ESR, and Python package patches.\n\n"
    )
    if f"## {nxt}" not in changelog:
        CHANGELOG.write_text(changelog.replace("# Changelog\n\n", f"# Changelog\n\n{entry}", 1), encoding="utf-8")
    print(nxt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
