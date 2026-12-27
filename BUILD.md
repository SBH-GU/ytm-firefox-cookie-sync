# Build and architecture

This document describes how YTM Firefox Cookie Sync is built, scanned, published, installed, and updated.

## Architecture

```text
Phone / desktop browser
        |
        |  Home Assistant Ingress (admin-only)
        v
+---------------------------+
| Python control server     |
|  - status / start / sync  |
|  - noVNC reverse proxy    |
+-------------+-------------+
              |
              | on demand only
              v
     Xvfb :99  ->  x11vnc  ->  websockify/noVNC
              |
              v
     Firefox ESR  (profile: /data/firefox-profile)
              |
              | SIGTERM, cookies flushed, no logout
              v
     WAL-safe cookies.sqlite snapshot
              |
              v
     Music Assistant 2.10/2.11
     config/providers/reconfigure
     config/flows/submit
              |
              v
     Health monitor -> HA sensor + optional notify
```

### Components

| Component | Role |
| --- | --- |
| Ingress panel | Mobile-friendly UI served on port 8099. No host ports are published. |
| Python control server | aiohttp app for status, browser lifecycle, cookie sync, and health checks. |
| Xvfb | Virtual display created only while Firefox is running. |
| x11vnc | Shares the virtual display on localhost only. |
| websockify / noVNC | Browser-based remote display proxied through Ingress. |
| Firefox ESR | Opens `https://music.youtube.com` with a persistent low-memory profile. |
| Cookie reader | Snapshots `cookies.sqlite` with the SQLite backup API, or copies WAL/SHM sidecars first. |
| Music Assistant client | Uses HTTP `/api` and falls back to WebSocket `/ws`. Reconfigure preserves `username` and `po_token_server_url`. |
| Health monitor | Rechecks the `ytmusic` provider on a timer and after Music Assistant restarts. |
| Supervisor integration | Writes `sensor.ytm_firefox_cookie_sync` and can call a configured notify service. |

Firefox does not run 24/7. **Start Firefox (Sign In)** launches the display stack. **Sync Cookies & Close Firefox** stops Firefox with SIGTERM so cookies are written without logging out.

Licenses and corresponding-source pointers for Firefox ESR, x11vnc, noVNC, websockify, Xvfb, aiohttp, the Home Assistant base image, and other Alpine packages in the GHCR images are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Security model

- Home Assistant OS Protection Mode stays on. The add-on does not request host network, Docker, or privileged hardware access.
- Ingress is admin-only (`panel_admin: true`).
- No host ports are mapped. VNC listens on localhost inside the container.
- The Music Assistant token is stored as an add-on password option.
- Cookie values, tokens, and passwords are redacted from logs and API responses.
- The Firefox profile stays in add-on `/data` and is not copied into the image.
- CI runs unit tests, metadata validation, Ruff, Bandit, pip-audit, and Trivy filesystem, Dockerfile, and image scans.
- Dependabot opens weekly update PRs for GitHub Actions, the Dockerfile base image, and Python requirements.

The container runs as root because the Supervisor mounts `/data` for the add-on and the process must prepare that directory. Trivy rule DS-0002 is ignored for that reason.

## Version and image strategy

`config.yaml` sets:

```yaml
version: "1.0.0"
image: "ghcr.io/sbh-gu/ytm-firefox-cookie-sync-{arch}"
```

Home Assistant pulls `ghcr.io/sbh-gu/ytm-firefox-cookie-sync-amd64:<version>` or the `aarch64` equivalent. Auto-update only installs a build when `version` changes.

Weekly GHCR rebuilds therefore bump the patch version (`1.0.0` → `1.0.1`) and publish matching tags. That is what lets the HAOS Auto-update toggle pick up Firefox ESR and Alpine security patches.

## Local build and test

Requirements: Docker, Python 3.12+, and the packages in `requirements-dev.txt` plus `requirements-security.txt`.

```bash
python3 -m pip install -r requirements-dev.txt -r requirements-security.txt
python3 -m pytest -q
python3 scripts/validate_addon.py
ruff check ytm_firefox_cookie_sync/rootfs/opt scripts tests
bandit -r ytm_firefox_cookie_sync/rootfs/opt scripts -ll
pip-audit -r requirements-dev.txt
pip-audit -r ytm_firefox_cookie_sync/requirements.txt
docker build -t ytm-firefox-cookie-sync:local ./ytm_firefox_cookie_sync
```

`scripts/validate_addon.py` checks `repository.yaml`, required `config.yaml` keys, architectures, the GHCR `image:` value, Ingress panel settings, required options, and that the Dockerfile installs Firefox ESR.

### Dockerfile

1. Start from `ghcr.io/home-assistant/base-python:3.14-alpine3.24`.
2. Upgrade Alpine packages, then install Firefox ESR, Xvfb, x11vnc, noVNC, and websockify.
3. Install Python runtime requirements and remove unused build tools from the final image.
4. Copy the add-on root filesystem and start `/run.sh`.

## GitHub Actions

### CI (`.github/workflows/ci.yml`)

Runs on every push and pull request:

- unit tests and metadata validation
- Ruff, Bandit, and pip-audit
- Trivy filesystem and Dockerfile scans
- Docker build and Trivy image scan

HIGH or CRITICAL findings with an available fix fail the workflow. Results are printed as tables in the job log.

### Weekly and main GHCR builds (`.github/workflows/ghcr.yml`)

Runs on push to `main`, manual `workflow_dispatch`, and Mondays at 04:00 UTC.

- Builds `linux/amd64` and `linux/arm64`
- Publishes `ghcr.io/sbh-gu/ytm-firefox-cookie-sync-amd64` and `...-aarch64`
- Tags each image with the add-on version and `latest`
- On the weekly schedule, bumps the patch version first so HAOS Auto-update can see a new release

The workflow needs `contents: write` and `packages: write`. If `main` is protected, allow the GitHub Actions bot to push the weekly version bump, or run **Publish GHCR** manually after bumping `config.yaml`.

## First publish: make GHCR packages public

The first successful `main` build creates private GHCR packages by default. HAOS cannot pull a private package.

1. Merge this repository to `main` and wait for **Publish GHCR** to finish.
2. Open each package:
   - `https://github.com/SBH-GU/ytm-firefox-cookie-sync/pkgs/container/ytm-firefox-cookie-sync-amd64`
   - `https://github.com/SBH-GU/ytm-firefox-cookie-sync/pkgs/container/ytm-firefox-cookie-sync-aarch64`
3. Package settings → Change visibility → Public.

Until those packages exist and are public, Supervisor installs fail with an image pull error.

## HAOS install and auto-update

1. Add `https://github.com/SBH-GU/ytm-firefox-cookie-sync` as a custom add-on repository.
2. Install **YTM Firefox Cookie Sync**.
3. Enable **Auto-update** on the add-on page.
4. After a weekly version bump and GHCR publish, HAOS detects the new `version` and pulls the matching `{arch}` image.

## Local fallback

If you want HAOS to build on the device instead of pulling GHCR:

1. Fork or copy this repository.
2. Remove the `image:` line from `ytm_firefox_cookie_sync/config.yaml`.
3. Add that repository URL in Home Assistant.

Supervisor builds locally only when `image:` is omitted. Keep `image:` in the published repository so Auto-update can pull weekly patched builds.

## Troubleshooting and recovery

| Symptom | What to do |
| --- | --- |
| Install fails with image pull error | Wait for the first `main` GHCR build and make both packages public. |
| Auto-update never appears | Confirm `config.yaml` version increased and the matching GHCR tag exists. |
| Token not configured | Set `music_assistant_token` and restart the add-on. |
| Cookie missing `__Secure-3PAPISID` | Finish YouTube Music sign-in, open a library page, then sync again. |
| Username could not be preserved | Configure the YouTube Music provider in Music Assistant first. |
| Firefox view is blank | Wait a few seconds, then reload the Ingress panel. |
| Need a clean browser profile | Stop the add-on and delete `/data/firefox-profile` from the add-on data volume, then start again. |
| Weekly bump did not land on `main` | Check branch protection and the **Publish GHCR** logs, then run the workflow manually. |

## Licenses

This repository is MIT-licensed. See [LICENSE](LICENSE). Third-party attributions for the container image and Python runtime are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Maintainer

@SBH-GU
