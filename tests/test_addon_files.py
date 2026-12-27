from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_repository_and_config_metadata() -> None:
    repo = yaml.safe_load((ROOT / "repository.yaml").read_text(encoding="utf-8"))
    config = yaml.safe_load(
        (ROOT / "ytm_firefox_cookie_sync" / "config.yaml").read_text(encoding="utf-8")
    )
    assert repo["url"] == "https://github.com/SBH-GU/ytm-firefox-cookie-sync"
    assert repo["maintainer"] == "@SBH-GU"
    assert config["image"] == "ghcr.io/sbh-gu/ytm-firefox-cookie-sync-{arch}"
    assert config["ingress"] is True
    assert set(config["arch"]) == {"amd64", "aarch64"}
    assert config["panel_title"] == "YTM Firefox Sync"


def test_docs_and_source_contain_no_private_contact_data() -> None:
    import re

    email = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
    remote_ui = "nabu" + ".casa"
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in {".git", "__pycache__", ".pytest_cache"} for part in path.parts):
            continue
        if path.suffix.lower() in {".png", ".pyc"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert remote_ui not in text.lower(), f"{path} contains a private remote UI host"
        for match in email.findall(text):
            if match.lower().endswith("@users.noreply.github.com"):
                continue
            raise AssertionError(f"{path} contains an email address: {match}")
