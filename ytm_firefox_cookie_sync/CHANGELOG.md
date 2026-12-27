# Changelog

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
