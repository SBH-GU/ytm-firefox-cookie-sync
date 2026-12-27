"""Add-on entry point."""

from __future__ import annotations

import asyncio
import logging

from aiohttp import web

from .addon_config import INGRESS_PORT, load_options, profile_dir
from .browser import BrowserManager
from .ha_client import HomeAssistantClient
from .health import HealthMonitor
from .redact import configure_logging
from .server import create_app

LOGGER = logging.getLogger(__name__)


async def _run() -> None:
    options = load_options()
    configure_logging(options.log_level)
    profile = profile_dir()
    profile.mkdir(parents=True, exist_ok=True)

    browser = BrowserManager(profile)
    browser.prepare_profile()
    ha = HomeAssistantClient()
    health = HealthMonitor(ha, firefox_running=lambda: browser.running)
    app = create_app(browser=browser, health=health, ha=ha)
    runner = web.AppRunner(app)
    await runner.setup()
    # Home Assistant Ingress reaches the add-on from the Supervisor network.
    site = web.TCPSite(runner, "0.0.0.0", INGRESS_PORT)  # nosec B104
    await site.start()
    LOGGER.info("YTM Firefox Cookie Sync listening on port %s", INGRESS_PORT)
    health.start()
    try:
        await asyncio.Event().wait()
    finally:
        await health.stop()
        await browser.stop(close_firefox=True)
        await ha.close()
        await runner.cleanup()


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
