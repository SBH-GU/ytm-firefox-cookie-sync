"""On-demand Firefox, Xvfb, and VNC process manager."""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
import signal
from pathlib import Path

LOGGER = logging.getLogger(__name__)

DISPLAY = os.environ.get("DISPLAY", ":99")
VNC_PORT = 5900
NOVNC_PORT = 6080
YTM_URL = "https://music.youtube.com"

# Child stderr used to go to DEVNULL, which hid why Xvfb exited on 1.0.2.
# Each child now writes stderr to its own file so failures can be logged.
LOG_DIR = Path("/tmp")  # nosec B108
STDERR_TAIL_BYTES = 4000
X11_SOCKET_DIR = Path("/tmp/.X11-unix")  # nosec B108

USER_JS = """\
// Low-memory, no-telemetry profile. Cookies persist across Firefox exits.
user_pref("toolkit.telemetry.enabled", false);
user_pref("toolkit.telemetry.unified", false);
user_pref("datareporting.healthreport.uploadEnabled", false);
user_pref("datareporting.policy.dataSubmissionEnabled", false);
user_pref("app.shield.optoutstudies.enabled", false);
user_pref("browser.discovery.enabled", false);
user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("browser.startup.homepage_override.mstone", "ignore");
user_pref("browser.aboutwelcome.enabled", false);
user_pref("trailhead.firstrun.didSeeAboutWelcome", true);
user_pref("browser.sessionstore.resume_from_crash", false);
user_pref("browser.sessionstore.max_tabs_undo", 0);
user_pref("privacy.sanitize.sanitizeOnShutdown", false);
user_pref("privacy.clearOnShutdown.cookies", false);
user_pref("privacy.clearOnShutdown.sessions", false);
user_pref("network.cookie.lifetimePolicy", 0);
user_pref("network.cookie.cookieBehavior", 0);
user_pref("layers.acceleration.disabled", true);
user_pref("gfx.webrender.all", false);
user_pref("media.hardware-video-decoding.enabled", false);
user_pref("media.ffmpeg.vaapi.enabled", false);
user_pref("browser.cache.disk.enable", false);
user_pref("browser.cache.memory.enable", true);
user_pref("browser.cache.memory.capacity", 65536);
user_pref("browser.sessionhistory.max_entries", 5);
user_pref("dom.ipc.processCount", 1);
user_pref("dom.ipc.processCount.webIsolated", 1);
user_pref("browser.tabs.unloadOnLowMemory", true);
user_pref("toolkit.cosmeticAnimations.enabled", false);
user_pref("ui.prefersReducedMotion", 1);
user_pref("browser.ml.enable", false);
user_pref("extensions.pocket.enabled", false);
user_pref("identity.fxaccounts.enabled", false);
user_pref("browser.formfill.enable", false);
user_pref("signon.rememberSignons", false);
user_pref("security.sandbox.warn_unprivileged_namespaces", false);
"""


class BrowserError(Exception):
    """Raised when the on-demand browser stack cannot start or stop."""


def _display_number() -> str:
    return DISPLAY.lstrip(":").split(".")[0]


def display_socket_path() -> Path:
    return X11_SOCKET_DIR / f"X{_display_number()}"


def prepare_display_dirs() -> None:
    """Make sure /tmp/.X11-unix exists and drop a stale X lock from a crash."""
    X11_SOCKET_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(X11_SOCKET_DIR, 0o1777)  # nosec B103 - standard sticky mode for the X11 socket dir
    except OSError as err:
        LOGGER.warning("Could not chmod %s: %s", X11_SOCKET_DIR, err)

    number = _display_number()
    lock = Path("/tmp") / f".X{number}-lock"  # nosec B108
    if not lock.exists():
        return
    pid: int | None = None
    try:
        pid = int(lock.read_text(encoding="ascii", errors="replace").strip())
    except (OSError, ValueError):
        pid = None
    if pid is not None and pid > 0 and _pid_alive(pid):
        LOGGER.warning("X lock %s belongs to running pid %s; leaving it", lock, pid)
        return
    LOGGER.warning("Removing stale X lock %s (pid %s is not running)", lock, pid)
    for stale in (lock, Path("/tmp") / f".tX{number}-lock", display_socket_path()):  # nosec B108
        try:
            stale.unlink(missing_ok=True)
        except OSError as err:
            LOGGER.warning("Could not remove %s: %s", stale, err)


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


class BrowserManager:
    """Start Firefox only while the user is signing in."""

    def __init__(self, profile_dir: Path) -> None:
        self.profile_dir = profile_dir
        self._lock = asyncio.Lock()
        self._xvfb: asyncio.subprocess.Process | None = None
        self._vnc: asyncio.subprocess.Process | None = None
        self._websockify: asyncio.subprocess.Process | None = None
        self._firefox: asyncio.subprocess.Process | None = None
        self._dbus: asyncio.subprocess.Process | None = None
        self._stderr_paths: dict[str, Path] = {}
        self._stderr_handles: list = []

    @property
    def running(self) -> bool:
        return self._firefox is not None and self._firefox.returncode is None

    def status(self) -> dict[str, bool | int | None]:
        return {
            "firefox_running": self.running,
            "display_running": self._xvfb is not None and self._xvfb.returncode is None,
            "vnc_running": self._vnc is not None and self._vnc.returncode is None,
            "novnc_port": NOVNC_PORT if self.running else None,
        }

    def prepare_profile(self) -> None:
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        user_js = self.profile_dir / "user.js"
        user_js.write_text(USER_JS, encoding="utf-8")

    def _stderr_target(self, name: str):
        """Open a fresh stderr log for a child process."""
        path = LOG_DIR / f"ytm-{name}.stderr.log"
        try:
            handle = open(path, "wb")  # noqa: SIM115 - closed in _close_stderr_handles
        except OSError as err:
            LOGGER.warning("Could not open %s for %s stderr: %s", path, name, err)
            return asyncio.subprocess.DEVNULL
        self._stderr_paths[name] = path
        self._stderr_handles.append(handle)
        return handle

    def stderr_tail(self, name: str) -> str:
        path = self._stderr_paths.get(name)
        if path is None:
            return ""
        try:
            with open(path, "rb") as handle:
                handle.seek(0, os.SEEK_END)
                size = handle.tell()
                handle.seek(max(0, size - STDERR_TAIL_BYTES))
                data = handle.read()
        except OSError:
            return ""
        return data.decode("utf-8", errors="replace").strip()

    def _describe_exit(self, name: str, proc: asyncio.subprocess.Process | None) -> str:
        rc = None if proc is None else proc.returncode
        detail = self.stderr_tail(name)
        text = f"{name} exit code {rc}"
        if detail:
            text += f"; stderr: {detail}"
        else:
            text += "; stderr: <empty>"
        return text

    def _close_stderr_handles(self) -> None:
        for handle in self._stderr_handles:
            try:
                handle.close()
            except OSError:
                pass
        self._stderr_handles = []

    async def start(self) -> None:
        async with self._lock:
            if self.running:
                return
            self.prepare_profile()
            try:
                await self._start_unlocked()
            except Exception:
                await self._stop_unlocked(close_firefox=True)
                raise

    async def stop(self, close_firefox: bool = True) -> None:
        """Stop the display stack. Firefox is closed with SIGTERM so cookies flush."""
        async with self._lock:
            await self._stop_unlocked(close_firefox=close_firefox)

    async def _start_unlocked(self) -> None:
        firefox_bin = _firefox_binary()
        xvfb_bin = _require_bin("Xvfb")
        vnc_bin = _require_bin("x11vnc")
        websockify_bin = _require_bin("websockify")

        env = os.environ.copy()
        env["DISPLAY"] = DISPLAY
        env["HOME"] = str(self.profile_dir.parent)
        env["LIBGL_ALWAYS_SOFTWARE"] = "1"
        env.setdefault("XDG_RUNTIME_DIR", "/tmp/ytm-runtime")  # nosec B108
        try:
            Path(env["XDG_RUNTIME_DIR"]).mkdir(mode=0o700, parents=True, exist_ok=True)
        except OSError:
            pass

        prepare_display_dirs()

        dbus_bin = shutil.which("dbus-daemon")
        if dbus_bin:
            self._dbus = await asyncio.create_subprocess_exec(
                dbus_bin,
                "--session",
                "--nofork",
                "--nopidfile",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=self._stderr_target("dbus"),
                env=env,
            )

        self._xvfb = await asyncio.create_subprocess_exec(
            xvfb_bin,
            DISPLAY,
            "-screen",
            "0",
            "1280x800x24",
            "-ac",
            "-nolisten",
            "tcp",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=self._stderr_target("Xvfb"),
        )
        await self._wait_for_display(self._xvfb)

        self._vnc = await asyncio.create_subprocess_exec(
            vnc_bin,
            "-display",
            DISPLAY,
            "-rfbport",
            str(VNC_PORT),
            "-localhost",
            "-nopw",
            "-forever",
            "-shared",
            "-quiet",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=self._stderr_target("x11vnc"),
            env=env,
        )
        await asyncio.sleep(0.4)
        if self._vnc.returncode is not None:
            raise BrowserError(
                "x11vnc exited immediately after start: "
                + self._describe_exit("x11vnc", self._vnc)
            )

        novnc_web = _novnc_web_root()
        websockify_args = [websockify_bin, "--heartbeat", "30"]
        if novnc_web:
            websockify_args.extend(["--web", str(novnc_web)])
        websockify_args.extend([str(NOVNC_PORT), f"localhost:{VNC_PORT}"])
        self._websockify = await asyncio.create_subprocess_exec(
            *websockify_args,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=self._stderr_target("websockify"),
        )
        await asyncio.sleep(0.3)
        if self._websockify.returncode is not None:
            raise BrowserError(
                "websockify exited immediately after start: "
                + self._describe_exit("websockify", self._websockify)
            )

        self._firefox = await asyncio.create_subprocess_exec(
            firefox_bin,
            "--no-remote",
            "--new-instance",
            "--profile",
            str(self.profile_dir),
            YTM_URL,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=self._stderr_target("firefox"),
            env=env,
        )
        await asyncio.sleep(1.0)
        if self._firefox.returncode is not None:
            raise BrowserError(
                "Firefox exited immediately after start: "
                + self._describe_exit("firefox", self._firefox)
            )
        LOGGER.info("Firefox started on demand for YouTube Music sign-in")

    async def _wait_for_display(self, proc: asyncio.subprocess.Process) -> None:
        # Xvfb publishes its socket in the standard X11 directory.
        socket_path = display_socket_path()
        for _ in range(50):
            if proc.returncode is not None:
                # Give the stderr file a moment to flush.
                await asyncio.sleep(0.05)
                detail = self._describe_exit("Xvfb", proc)
                LOGGER.error("Xvfb exited before the display was ready: %s", detail)
                raise BrowserError(f"Xvfb exited before the display was ready ({detail})")
            if socket_path.exists():
                return
            await asyncio.sleep(0.1)
        detail = self.stderr_tail("Xvfb")
        raise BrowserError(
            "Timed out waiting for the virtual display"
            + (f" (Xvfb stderr: {detail})" if detail else "")
        )

    async def _stop_unlocked(self, close_firefox: bool) -> None:
        if close_firefox:
            await _terminate(self._firefox, "Firefox", timeout=20)
            self._firefox = None
            # Give Firefox a moment to checkpoint cookies.sqlite WAL on exit.
            await asyncio.sleep(0.5)
        await _terminate(self._websockify, "websockify")
        await _terminate(self._vnc, "x11vnc")
        await _terminate(self._xvfb, "Xvfb")
        await _terminate(self._dbus, "dbus")
        self._websockify = None
        self._vnc = None
        self._xvfb = None
        self._dbus = None
        self._close_stderr_handles()
        if close_firefox:
            LOGGER.info("Firefox stopped without clearing the saved profile")


def _firefox_binary() -> str:
    for name in ("firefox-esr", "firefox"):
        path = shutil.which(name)
        if path:
            return path
    raise BrowserError("firefox-esr is not installed in this add-on image")


def _require_bin(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise BrowserError(f"{name} is not installed in this add-on image")
    return path


def _novnc_web_root() -> Path | None:
    for candidate in (
        Path("/usr/share/novnc"),
        Path("/usr/share/novnc/"),
        Path("/usr/share/webapps/novnc"),
    ):
        if candidate.is_dir():
            return candidate
    return None


async def _terminate(
    proc: asyncio.subprocess.Process | None, name: str, timeout: float = 8
) -> None:
    if proc is None or proc.returncode is not None:
        return
    try:
        proc.send_signal(signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        await asyncio.wait_for(proc.wait(), timeout=timeout)
    except TimeoutError:
        LOGGER.warning("%s did not exit after SIGTERM; sending SIGKILL", name)
        try:
            proc.kill()
        except ProcessLookupError:
            return
        await proc.wait()
