# YTM Firefox Cookie Sync

Home Assistant OS add-on repository that runs Firefox on demand, captures YouTube Music cookies, and syncs them into Music Assistant.

Chrome-exported YouTube cookies often expire within hours because of Device Bound Session Credentials. Firefox cookies last longer. This add-on also closes Firefox after a successful sync so an open `music.youtube.com` tab cannot rotate the session.

See [BUILD.md](BUILD.md) for architecture, security, local builds, CI, GHCR publishing, and HAOS auto-update.

## Disclaimer

This is an unofficial community project. It is not affiliated with or endorsed by Google, YouTube, Mozilla, Home Assistant, or Music Assistant. A valid YouTube Music account is required.

## Install

1. Wait until the first `main` GHCR build has published public images. See [BUILD.md](BUILD.md#first-publish-make-ghcr-packages-public).
2. In Home Assistant, open **Settings → Apps** (or **Settings → Add-ons**).
3. Open the add-on store, then **Repositories**.
4. Add this repository URL:

   `https://github.com/SBH-GU/ytm-firefox-cookie-sync`

5. Install **YTM Firefox Cookie Sync**. HAOS pulls `ghcr.io/sbh-gu/ytm-firefox-cookie-sync-{arch}` for the version in `config.yaml`.
6. Open the add-on **Configuration** tab and set:
   - **Music Assistant token**: a long-lived token from Music Assistant **Settings → Profile → Security**
   - **Music Assistant URL**: leave empty to use the official Music Assistant add-on address, or set your own URL
7. Start the add-on, enable **Auto-update** if you want weekly patched builds, and open the **YTM Firefox Sync** panel.

[Add this repository to Home Assistant](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FSBH-GU%2Fytm-firefox-cookie-sync)

To build on the device instead of pulling GHCR, remove `image:` from `config.yaml` in a local copy of this repository. Details are in [BUILD.md](BUILD.md#local-fallback).

## Use

1. Tap **Start Firefox (Sign In)**.
2. Sign in to YouTube Music in the embedded Firefox view.
3. Open a library page so the session cookies are written.
4. Tap **Sync Cookies & Close Firefox**.

Firefox stays stopped until you start it again. The persistent profile lives under the add-on data directory, so you usually do not need to sign in from scratch.

## Privacy

Cookie values, tokens, and passwords are never written to the add-on log or returned by the Ingress API.

## Licenses & Third-Party Attributions

This repository is licensed under the MIT License. See [LICENSE](LICENSE).

The published GHCR images redistribute third-party software, including Firefox ESR, x11vnc, noVNC, websockify, Xvfb, aiohttp, the Home Assistant base Python image, and Alpine Linux packages. Licenses, upstream projects, and corresponding-source pointers are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Maintainer

@SBH-GU
