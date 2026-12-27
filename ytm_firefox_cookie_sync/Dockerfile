ARG BUILD_FROM=ghcr.io/home-assistant/base-python:3.14-alpine3.24
FROM ${BUILD_FROM}

ARG BUILD_VERSION=1.0.4
ARG BUILD_ARCH

COPY requirements.txt /tmp/requirements.txt

# Firefox ESR, a virtual display, and a lightweight VNC stack.
# Community packages are required for firefox-esr, x11vnc, and novnc.
# xkbcomp and xkeyboard-config are what Xvfb runs to compile its keymap;
# font-misc-misc provides the "fixed"/"cursor" fonts Xvfb loads at startup.
# They are listed explicitly so they stay installed even if a dependency changes.
# apk upgrade picks up Alpine security patches published after the base image.
RUN apk upgrade --no-cache \
    && apk add --no-cache \
        firefox-esr \
        xvfb \
        x11vnc \
        novnc \
        websockify \
        dbus \
        xkbcomp \
        xkeyboard-config \
        font-misc-misc \
        font-dejavu \
        ttf-freefont \
        mesa-gl \
        libx11 \
        libxcomposite \
        libxdamage \
        libxext \
        libxfixes \
        libxrandr \
        libxtst \
    && pip3 install --no-cache-dir -r /tmp/requirements.txt \
    && pip3 uninstall -y pip \
    && rm -f /usr/bin/tempio \
    && rm -rf /tmp/* /var/cache/apk/* /root/.cache

COPY rootfs /

RUN chmod a+x /run.sh \
    && mkdir -p /data/firefox-profile /opt/ytm_firefox_cookie_sync

ENV PYTHONPATH=/opt \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DISPLAY=:99

# Fail the build if the Python runtime cannot import its stdlib or the app,
# and make sure the noVNC websocket proxy is present and runnable.
# Then start the real virtual display exactly as browser.py does and require
# that it creates /tmp/.X11-unix/X99 and stays alive, so a missing xkbcomp,
# keyboard layout, or font fails the build instead of the user's sign-in.
RUN python3 -c "import encodings, aiohttp, ytm_firefox_cookie_sync; print('smoke-ok')" \
    && command -v websockify \
    && websockify --help >/dev/null \
    && command -v xkbcomp \
    && x11vnc -version 2>&1 | head -n 1 \
    && firefox-esr --version \
    && rm -rf /tmp/.X11-unix /tmp/.X99-lock \
    && (Xvfb :99 -screen 0 1280x800x24 -ac -nolisten tcp >/tmp/xvfb-smoke.log 2>&1 & echo $! >/tmp/xvfb-smoke.pid) \
    && for i in $(seq 1 100); do [ -S /tmp/.X11-unix/X99 ] && break; sleep 0.1; done \
    && if [ ! -S /tmp/.X11-unix/X99 ] || ! kill -0 "$(cat /tmp/xvfb-smoke.pid)"; then \
        echo "Xvfb smoke test failed:" >&2; cat /tmp/xvfb-smoke.log >&2; exit 1; \
       fi \
    && sleep 1 \
    && if ! kill -0 "$(cat /tmp/xvfb-smoke.pid)"; then \
        echo "Xvfb exited during smoke test:" >&2; cat /tmp/xvfb-smoke.log >&2; exit 1; \
       fi \
    && kill "$(cat /tmp/xvfb-smoke.pid)" \
    && for i in $(seq 1 50); do kill -0 "$(cat /tmp/xvfb-smoke.pid)" 2>/dev/null || break; sleep 0.1; done \
    && echo "xvfb-smoke-ok" \
    && rm -rf /tmp/.X11-unix /tmp/.X99-lock /tmp/xvfb-smoke.log /tmp/xvfb-smoke.pid

LABEL \
    io.hass.version="${BUILD_VERSION}" \
    io.hass.type="addon" \
    io.hass.arch="${BUILD_ARCH}" \
    org.opencontainers.image.title="YTM Firefox Cookie Sync" \
    org.opencontainers.image.description="On-demand Firefox for YouTube Music cookie sync into Music Assistant" \
    org.opencontainers.image.source="https://github.com/SBH-GU/ytm-firefox-cookie-sync" \
    org.opencontainers.image.licenses="MIT"

# The Home Assistant base image uses s6 as PID 1. This add-on runs a single
# process tree, so replace the default entrypoint and let Docker init reap children.
ENTRYPOINT []
CMD ["/run.sh"]
