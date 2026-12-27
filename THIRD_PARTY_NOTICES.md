# Third-party notices

YTM Firefox Cookie Sync is licensed under the MIT License. See [LICENSE](LICENSE).

Published GHCR images (`ghcr.io/sbh-gu/ytm-firefox-cookie-sync-{arch}`) redistribute third-party software from the Home Assistant base image, Alpine Linux packages, and the Python runtime. Those components keep their own licenses. This file records attribution and source pointers for the major components bundled in the add-on container.

The add-on image is built from [`ytm_firefox_cookie_sync/Dockerfile`](ytm_firefox_cookie_sync/Dockerfile) on `ghcr.io/home-assistant/base-python:3.14-alpine3.24`. Package versions follow Alpine Linux 3.24 at image build time.

## Corresponding source

This project redistributes unmodified Alpine Linux packages. Corresponding source for GPL, LGPL, and MPL binaries in the GHCR images is available from:

1. The upstream project listed for each component below.
2. Alpine Linux [`aports`](https://gitlab.alpinelinux.org/alpine/aports), which stores the `APKBUILD` recipe, patches, checksums, and source URLs used to build each package. The 3.24 stable tree is at [https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable).
3. Alpine source archives referenced by those `APKBUILD` files, including [https://distfiles.alpinelinux.org/](https://distfiles.alpinelinux.org/).

To inspect a package recipe, open the matching `aports` directory and read `APKBUILD`. The `source=` field names the upstream tarball and any Alpine patches. Alpine package pages at [https://pkgs.alpinelinux.org/packages](https://pkgs.alpinelinux.org/packages) list the license, origin, and aports path for the installed package.

If a published image and these pointers ever diverge, use the Alpine package version installed in that image (`apk info -v`) and the matching `aports` commit recorded on the Alpine package page.

## Major components

### Mozilla Firefox ESR

- **Role:** Browser used to sign in to YouTube Music and persist the Firefox cookie store.
- **Alpine package:** `firefox-esr` (community)
- **License:** MPL-2.0. Alpine package metadata also records additional licenses present in the Firefox tree: `GPL-3.0-only AND LGPL-2.1-only AND LGPL-3.0-only AND MPL-2.0`.
- **Upstream project:** [https://www.mozilla.org/firefox/](https://www.mozilla.org/firefox/)
- **Upstream source archives:** [https://archive.mozilla.org/pub/firefox/releases/](https://archive.mozilla.org/pub/firefox/releases/)
- **License text:** [https://www.mozilla.org/MPL/2.0/](https://www.mozilla.org/MPL/2.0/)
- **Alpine package page:** [https://pkgs.alpinelinux.org/package/v3.24/community/x86_64/firefox-esr](https://pkgs.alpinelinux.org/package/v3.24/community/x86_64/firefox-esr)
- **Alpine aports:** [https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/community/firefox-esr](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/community/firefox-esr)

MPL-2.0 requires that recipients of the executable form be told how to obtain the corresponding source. Use the Mozilla source archive for the Firefox ESR version installed in the image, or the Alpine `firefox-esr` `APKBUILD` for the exact tarball and patches used to build that package.

### x11vnc

- **Role:** Shares the on-demand Xvfb display on localhost for the Ingress noVNC view.
- **Alpine package:** `x11vnc` (community)
- **License:** GPL-2.0-or-later
- **Upstream project:** [https://github.com/LibVNC/x11vnc](https://github.com/LibVNC/x11vnc)
- **License text:** [https://www.gnu.org/licenses/old-licenses/gpl-2.0.html](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html)
- **Alpine package page:** [https://pkgs.alpinelinux.org/package/v3.24/community/x86_64/x11vnc](https://pkgs.alpinelinux.org/package/v3.24/community/x86_64/x11vnc)
- **Alpine aports / APKBUILD:** [https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/community/x11vnc](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/community/x11vnc) and [https://gitlab.alpinelinux.org/alpine/aports/-/blob/3.24-stable/community/x11vnc/APKBUILD](https://gitlab.alpinelinux.org/alpine/aports/-/blob/3.24-stable/community/x11vnc/APKBUILD)

**Corresponding source for x11vnc:** obtain the source from the upstream LibVNC/x11vnc repository, or from Alpine Linux `aports`. The Alpine `x11vnc` `APKBUILD` records the upstream source tarball, checksums, and any distribution patches used to produce the binary shipped in the GHCR image. Alpine source archives referenced by that recipe are published through [https://distfiles.alpinelinux.org/](https://distfiles.alpinelinux.org/).

### noVNC

- **Role:** Browser-based VNC client served through Home Assistant Ingress.
- **Alpine package:** `novnc` (community)
- **License:** MPL-2.0
- **Upstream project:** [https://github.com/novnc/noVNC](https://github.com/novnc/noVNC)
- **Project site:** [https://novnc.com/](https://novnc.com/)
- **License text:** [https://www.mozilla.org/MPL/2.0/](https://www.mozilla.org/MPL/2.0/)
- **Alpine package page:** [https://pkgs.alpinelinux.org/package/v3.24/community/x86_64/novnc](https://pkgs.alpinelinux.org/package/v3.24/community/x86_64/novnc)
- **Alpine aports:** [https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/community/novnc](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/community/novnc)

### websockify

- **Role:** WebSocket-to-TCP proxy used by noVNC.
- **Alpine package:** `websockify` (community)
- **License:** LGPL-3.0. Alpine package metadata records `LGPL-3.0-or-later`.
- **Upstream project:** [https://github.com/novnc/websockify](https://github.com/novnc/websockify)
- **License text:** [https://www.gnu.org/licenses/lgpl-3.0.html](https://www.gnu.org/licenses/lgpl-3.0.html)
- **Alpine package page:** [https://pkgs.alpinelinux.org/package/v3.24/community/x86_64/websockify](https://pkgs.alpinelinux.org/package/v3.24/community/x86_64/websockify)
- **Alpine aports:** [https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/community/websockify](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/community/websockify)

**Corresponding source for websockify:** obtain the source from the upstream novnc/websockify repository, or from the Alpine `websockify` `APKBUILD` and the source archives it references.

### Xvfb (X.Org Server)

- **Role:** Virtual framebuffer X server used only while Firefox is running.
- **Alpine package:** `xvfb` (community; origin `xorg-server`)
- **License:** MIT
- **Upstream project:** [https://www.x.org/](https://www.x.org/) and [https://gitlab.freedesktop.org/xorg/xserver](https://gitlab.freedesktop.org/xorg/xserver)
- **Alpine package page:** [https://pkgs.alpinelinux.org/package/v3.24/community/x86_64/xvfb](https://pkgs.alpinelinux.org/package/v3.24/community/x86_64/xvfb)
- **Alpine aports:** [https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/community/xorg-server](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/community/xorg-server)

### aiohttp

- **Role:** Python HTTP server and client library used by the add-on control plane.
- **License:** Apache-2.0
- **Upstream project:** [https://github.com/aio-libs/aiohttp](https://github.com/aio-libs/aiohttp)
- **License text:** [https://github.com/aio-libs/aiohttp/blob/master/LICENSE.txt](https://github.com/aio-libs/aiohttp/blob/master/LICENSE.txt)
- **Declared in:** [`ytm_firefox_cookie_sync/requirements.txt`](ytm_firefox_cookie_sync/requirements.txt)

The same requirements file also installs `setuptools` (MIT). Source: [https://github.com/pypa/setuptools](https://github.com/pypa/setuptools).

### Home Assistant Base Python Image and Alpine Linux

- **Base image:** `ghcr.io/home-assistant/base-python:3.14-alpine3.24`
- **Home Assistant docker-base license:** Apache-2.0
- **Home Assistant docker-base source:** [https://github.com/home-assistant/docker-base](https://github.com/home-assistant/docker-base)
- **Home Assistant license text:** [https://github.com/home-assistant/docker-base/blob/master/LICENSE](https://github.com/home-assistant/docker-base/blob/master/LICENSE)
- **Alpine Linux:** [https://www.alpinelinux.org/](https://www.alpinelinux.org/)
- **Alpine packages and licenses:** [https://pkgs.alpinelinux.org/packages](https://pkgs.alpinelinux.org/packages)
- **Alpine aports:** [https://gitlab.alpinelinux.org/alpine/aports](https://gitlab.alpinelinux.org/alpine/aports)

The Home Assistant base image and Alpine Linux ship many additional runtime libraries, each under the license recorded by Alpine for that package. Use the Alpine package index and `aports` for complete license metadata and source archives.

## Other runtime packages installed by the Dockerfile

[`ytm_firefox_cookie_sync/Dockerfile`](ytm_firefox_cookie_sync/Dockerfile) also installs these Alpine packages:

| Package as installed | Alpine origin / notes | License (Alpine 3.24) | Alpine aports |
| --- | --- | --- | --- |
| `dbus` | `dbus` (main) | AFL-2.1 OR GPL-2.0-or-later | [main/dbus](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/main/dbus) |
| `font-dejavu` | `font-dejavu` (main) | Bitstream-Vera | [main/font-dejavu](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/main/font-dejavu) |
| `ttf-freefont` | virtual package provided by `font-freefont` (main) | GPL-3.0-or-later | [main/font-freefont](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/main/font-freefont) |
| `mesa-gl` | subpackage of `mesa` (main) | MIT AND SGI-B-2.0 AND BSL-1.0 | [main/mesa](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/main/mesa) |
| `libx11` | `libx11` (main) | X11 | [main/libx11](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/main/libx11) |
| `libxcomposite` | `libxcomposite` (main) | MIT | [main/libxcomposite](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/main/libxcomposite) |
| `libxdamage` | `libxdamage` (main) | MIT | [main/libxdamage](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/main/libxdamage) |
| `libxext` | `libxext` (main) | MIT | [main/libxext](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/main/libxext) |
| `libxfixes` | `libxfixes` (main) | MIT | [main/libxfixes](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/main/libxfixes) |
| `libxrandr` | `libxrandr` (main) | MIT | [main/libxrandr](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/main/libxrandr) |
| `libxtst` | `libxtst` (main) | MIT | [main/libxtst](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable/main/libxtst) |

`apk add` also pulls transitive dependencies of Firefox ESR, Xvfb, x11vnc, noVNC, and the packages above. Complete package license metadata and source archives for every installed Alpine package are available from Alpine Linux `aports` and [https://pkgs.alpinelinux.org/packages](https://pkgs.alpinelinux.org/packages).

## Trademarks and non-affiliation

YouTube, YouTube Music, and Google are trademarks of Google LLC. Firefox and Mozilla are trademarks of the Mozilla Foundation. Home Assistant and Music Assistant are trademarks of their respective owners.

YTM Firefox Cookie Sync is an unofficial community project. It is not affiliated with, endorsed by, or sponsored by Google, YouTube, Mozilla, Home Assistant, Music Assistant, Alpine Linux, or the other upstream projects named in this file. Use of those names describes interoperability only.

This add-on requires a valid YouTube Music account. Use of YouTube Music remains subject to Google's terms.
