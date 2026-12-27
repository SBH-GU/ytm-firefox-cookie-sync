ARG BUILD_FROM=ghcr.io/home-assistant/base-python:3.14-alpine3.24
FROM ${BUILD_FROM}

ARG BUILD_VERSION=1.0.2
ARG BUILD_ARCH

COPY requirements.txt /tmp/requirements.txt

# Firefox ESR, a virtual display, and a lightweight VNC stack.
# Community packages are required for firefox-esr, x11vnc, and novnc.
# apk upgrade picks up Alpine security patches published after the base image.
RUN apk upgrade --no-cache \
    && apk add --no-cache \
        firefox-esr \
        xvfb \
        x11vnc \
        novnc \
        websockify \
        dbus \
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
RUN python3 -c "import encodings, aiohttp, ytm_firefox_cookie_sync; print('smoke-ok')" \
    && command -v websockify \
    && websockify --help >/dev/null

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
