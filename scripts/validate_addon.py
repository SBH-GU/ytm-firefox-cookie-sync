#!/usr/bin/env python3
"""Validate Home Assistant add-on repository metadata."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "ytm_firefox_cookie_sync"


def load_yaml(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"{path} must contain a mapping")
    return data


def main() -> int:
    repo = load_yaml(ROOT / "repository.yaml")
    config = load_yaml(ADDON / "config.yaml")
    errors: list[str] = []

    if repo.get("url") != "https://github.com/SBH-GU/ytm-firefox-cookie-sync":
        errors.append("repository.yaml url must point at SBH-GU/ytm-firefox-cookie-sync")
    if repo.get("maintainer") != "@SBH-GU":
        errors.append("repository.yaml maintainer must be @SBH-GU")

    for key in ("name", "version", "slug", "description", "arch"):
        if key not in config:
            errors.append(f"config.yaml missing {key}")
    if config.get("slug") != "ytm_firefox_cookie_sync":
        errors.append("config.yaml slug must be ytm_firefox_cookie_sync")
    if set(config.get("arch") or []) != {"amd64", "aarch64"}:
        errors.append("config.yaml must support amd64 and aarch64")
    if config.get("image") != "ghcr.io/sbh-gu/ytm-firefox-cookie-sync-{arch}":
        errors.append(
            "config.yaml image must be ghcr.io/sbh-gu/ytm-firefox-cookie-sync-{arch}"
        )
    if not config.get("ingress"):
        errors.append("ingress must be enabled")
    if config.get("panel_icon") != "mdi:music-note":
        errors.append("panel_icon must be mdi:music-note")
    if config.get("panel_title") != "YTM Firefox Sync":
        errors.append("panel_title must be YTM Firefox Sync")

    required_options = {
        "music_assistant_url",
        "music_assistant_token",
        "provider_instance_id",
        "check_interval_minutes",
        "auto_close_browser_after_sync",
        "notify_service",
        "log_level",
    }
    options = set((config.get("options") or {}).keys())
    missing = required_options - options
    if missing:
        errors.append(f"missing options: {sorted(missing)}")

    dockerfile = (ADDON / "Dockerfile").read_text(encoding="utf-8")
    if "firefox-esr" not in dockerfile:
        errors.append("Dockerfile must install firefox-esr")

    if errors:
        print("Validation failed:")
        for error in errors:
            print(f" - {error}")
        return 1
    print("repository.yaml and config.yaml are valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
