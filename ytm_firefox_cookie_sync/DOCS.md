# YTM Firefox Cookie Sync

This add-on runs Firefox only when you ask it to. Use the Ingress panel to sign in to YouTube Music, then push the Firefox cookie header into Music Assistant.

Full build, security, and update details are in the repository [BUILD.md](https://github.com/SBH-GU/ytm-firefox-cookie-sync/blob/main/BUILD.md).

This is an unofficial community project. It is not affiliated with or endorsed by Google, YouTube, Mozilla, Home Assistant, or Music Assistant. A valid YouTube Music account is required.

## Why Firefox

Music Assistant's YouTube Music provider authenticates with a single-line browser `Cookie` header. Cookies exported from Chrome often expire quickly. Firefox cookies typically last longer. Leaving a YouTube Music tab open also lets YouTube rotate the session, so this add-on stops Firefox after cookies are captured.

## Architecture

1. The Ingress panel talks to the Python control server.
2. **Start Firefox (Sign In)** launches Xvfb, x11vnc, websockify/noVNC, and Firefox ESR.
3. **Sync Cookies & Close Firefox** stops Firefox without logging out, snapshots `cookies.sqlite`, and reconfigures Music Assistant.
4. A health monitor updates `sensor.ytm_firefox_cookie_sync` and can send a notify service message when a new login is needed.

## Setup

1. Install and start Music Assistant, plus the YT Music PO Token Generator if you use that add-on.
2. Add the YouTube Music provider in Music Assistant once, including username and PO token server URL.
3. Create a Music Assistant long-lived token.
4. Paste the token into this add-on's **Music Assistant token** option.
5. Start this add-on and open **YTM Firefox Sync**.

## Options

| Option | Description |
| --- | --- |
| `music_assistant_url` | Music Assistant base URL. Empty uses `http://d5369777-music-assistant:8095`. |
| `music_assistant_token` | Long-lived Music Assistant token. Required. |
| `provider_instance_id` | Optional ytmusic instance id. Empty auto-detects the provider. |
| `check_interval_minutes` | Health check interval. Default `30`. |
| `auto_close_browser_after_sync` | Stop Firefox after a sync. Default on. |
| `notify_service` | Optional Home Assistant notify service used when a new login is needed. |
| `log_level` | `debug`, `info`, `warning`, or `error`. Cookie values are never logged. |

## Ingress panel

The panel shows Music Assistant connection status, YouTube Music provider health, last sync result, and whether Firefox is running.

- **Start Firefox (Sign In)** starts Xvfb, VNC, noVNC, and Firefox at `https://music.youtube.com`.
- **Sync Cookies & Close Firefox** stops Firefox without logging out, reads `cookies.sqlite`, and reconfigures the Music Assistant provider.
- **Stop Firefox** closes the browser and keeps the saved profile.
- **Check Health Now** refreshes provider status immediately.

The Firefox profile is stored in `/data/firefox-profile` and keeps cookies across add-on restarts.

## Music Assistant API

On Music Assistant 2.10 and 2.11, YouTube Music credentials live in encrypted setup data. This add-on updates them with the official flow:

1. `config/providers/reconfigure`
2. `config/flows/submit` with the new cookie plus the existing `username` and `po_token_server_url`

Those existing fields are copied from the reconfigure form and are never cleared.

## Updates

HAOS Auto-update pulls a new image when `config.yaml` `version` changes. Weekly GitHub Actions rebuilds bump the patch version and publish `ghcr.io/sbh-gu/ytm-firefox-cookie-sync-{arch}:<version>`. After the first `main` build, make both GHCR packages public.

## Security and privacy

- Protection Mode stays enabled. No host ports are published.
- Ingress is admin-only.
- Raw cookie strings are not logged or returned by the UI API.
- Firefox is not left running after a sync, which also reduces RAM use.
- CI runs tests, Bandit, Ruff, pip-audit, and Trivy scans.

## Troubleshooting

- **Image pull failed**: wait for the first GHCR publish and make the packages public.
- **Token not configured**: set `music_assistant_token` and restart the add-on.
- **Cookie is missing `__Secure-3PAPISID`**: finish signing in, open a YouTube Music library page, then sync again.
- **Existing username could not be read**: configure the YouTube Music provider in Music Assistant first so reconfigure can preserve it.
- **Firefox does not appear**: wait a few seconds after start, then reload the Ingress panel.
- **Need a clean profile**: stop the add-on, remove `/data/firefox-profile`, and start again.

## License

This add-on is MIT-licensed. See the repository [LICENSE](https://github.com/SBH-GU/ytm-firefox-cookie-sync/blob/main/LICENSE).

Third-party licenses and corresponding-source pointers for Firefox ESR, x11vnc, noVNC, websockify, Xvfb, aiohttp, the Home Assistant base image, and Alpine Linux packages are listed in [THIRD_PARTY_NOTICES.md](https://github.com/SBH-GU/ytm-firefox-cookie-sync/blob/main/THIRD_PARTY_NOTICES.md).
