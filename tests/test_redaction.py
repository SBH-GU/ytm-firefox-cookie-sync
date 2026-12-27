from __future__ import annotations

import logging

from ytm_firefox_cookie_sync.redact import RedactingFilter, redact_obj, redact_text

COOKIE = "__Secure-3PAPISID=super-secret-value; SAPISID=another-secret; SID=sid-secret"


def test_redact_text_hides_cookie_pairs_and_bearer_tokens() -> None:
    text = f"Cookie: {COOKIE} Authorization Bearer abc.def.ghi-token"
    redacted = redact_text(text)
    assert "super-secret-value" not in redacted
    assert "another-secret" not in redacted
    assert "sid-secret" not in redacted
    assert "abc.def.ghi-token" not in redacted
    assert "[redacted]" in redacted


def test_redact_obj_masks_sensitive_keys() -> None:
    payload = {
        "cookie": COOKIE,
        "music_assistant_token": "tok_live_123",
        "nested": {"password": "hunter2", "status": "ok"},
    }
    cleaned = redact_obj(payload)
    assert cleaned["cookie"] == "[redacted]"
    assert cleaned["music_assistant_token"] == "[redacted]"
    assert cleaned["nested"]["password"] == "[redacted]"
    assert cleaned["nested"]["status"] == "ok"


def test_logging_filter_redacts_cookie_header(caplog) -> None:
    logger = logging.getLogger("redact-test")
    logger.addFilter(RedactingFilter())
    with caplog.at_level(logging.INFO, logger="redact-test"):
        logger.info("syncing Cookie: %s", COOKIE)
    combined = " ".join(record.getMessage() for record in caplog.records)
    assert "super-secret-value" not in combined
    assert "SAPISID=another-secret" not in combined
