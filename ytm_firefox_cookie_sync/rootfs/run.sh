#!/bin/sh
set -eu

mkdir -p /data/firefox-profile /data/tmp
export PYTHONPATH=/opt
export PYTHONUNBUFFERED=1
export PYTHONDONTWRITEBYTECODE=1
export DISPLAY="${DISPLAY:-:99}"

exec python3 -m ytm_firefox_cookie_sync
