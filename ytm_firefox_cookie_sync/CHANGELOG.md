# Changelog

## 1.0.5

- Weekly rebuild with current Alpine, Firefox ESR, and Python package patches.

## 1.0.4

- Fix noVNC showing "Failed to connect to server" through Home Assistant Ingress. noVNC resolves a relative path against the folder of vnc.html (the ingress path plus /novnc/), and the UI passed the ingress path without a leading slash, so the browser requested the ingress path twice under /novnc/ and got 404. The UI now passes path=websockify, which resolves to the ingress path plus /novnc/websockify.
- Serve the noVNC WebSocket at /novnc/websockify as well as /websockify, registered before the /novnc/{path:.*} proxy.
- Complete the WebSocket handshake whether the client offers the binary subprotocol or no subprotocol.

## 1.0.3

- Fix "Start Firefox (Sign In)" failing with "Xvfb exited before the display was ready": Xvfb creates its lock file /tmp/.X99-lock with a hard link from /tmp/.tX99-lock, and the AppArmor profile allowed read, write, and lock on /tmp but not hard links. AppArmor denied the link, so Xvfb exited immediately with "Linking lock file (/tmp/.X99-lock) in place failed: Permission denied". The profile now allows hard links (l) on /tmp, /data, /dev/shm, /var/cache, and /root, and allows abstract Unix sockets.
- Record stderr from Xvfb, x11vnc, websockify, dbus-daemon, and Firefox in /tmp log files instead of discarding it, and include the exit code and stderr in the error shown in the add-on log when one of them exits early. x11vnc and websockify are now checked after start instead of being assumed to be running.
- Before starting Xvfb, create /tmp/.X11-unix with mode 1777 and remove a stale /tmp/.X99-lock left by a display that is no longer running.
- Install xkbcomp, xkeyboard-config, and font-misc-misc explicitly, and extend the build-time smoke test to start Xvfb on :99, confirm /tmp/.X11-unix/X99 appears and the server stays alive, then stop it, and to run x11vnc -version and firefox-esr --version.

## 1.0.2

- Fix startup failure ("/usr/local/bin/python3: No module named ytm_firefox_cookie_sync"): the AppArmor profile allowed /opt/** but not the /opt/ directory itself, so Python could not list /opt and did not find the app. Directory read rules are now included for /opt/, /etc/, /lib/, /usr/lib/, /usr/local/lib/, /usr/share/, /proc/, and /sys/.
- Allow file locking (k) on writable locations (/data, /tmp, /dev/shm, /run, /var/run, /var/cache, /root) so Firefox can lock its SQLite databases such as cookies.sqlite.
- Allow reading and executing programs and scripts under /bin, /usr/bin, and /usr/libexec, and executing Firefox child processes and helpers from /usr/lib/firefox-esr (the /usr/bin/firefox-esr launcher is a shell script).
- Set PYTHONDONTWRITEBYTECODE=1 so Python does not try to write .pyc files under /opt.

## 1.0.1

- Fix startup crash ("Fatal Python error: Failed to import encodings module"): the AppArmor profile did not allow the base-python interpreter in /usr/local to read its standard library under /usr/local/lib. The profile now permits /usr/local/bin/python* and /usr/local/lib/python3*.
- Add a build-time smoke test that imports encodings, aiohttp, and the app, and checks that websockify runs, so a broken runtime fails the image build.

## 1.0.0

- Initial release of the YTM Firefox Cookie Sync add-on.
- Publish multi-arch GHCR images and bump the patch version on weekly rebuilds so HAOS Auto-update can install security patches.
- Add Trivy, Bandit, Ruff, pip-audit, and Dependabot checks.
- On-demand Firefox ESR with noVNC through Home Assistant Ingress.
- WAL-safe cookie extraction from the persistent Firefox profile.
- Music Assistant 2.10/2.11 reconfigure flow that preserves username and PO token server URL.
- Background YouTube Music health checks, Home Assistant sensor updates, and optional re-login notifications.
