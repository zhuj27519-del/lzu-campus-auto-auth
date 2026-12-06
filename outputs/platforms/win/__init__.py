"""Windows backends: pywin32, wlanapi, Credential Manager, HKCU Run, Edge."""
from __future__ import annotations
from pathlib import Path
import sys

from platforms.base import Backends

PROBE_TIMEOUT = 7
LOGIN_TIMEOUT = 75


def probe_runner(script):
    """Run one probe round inside a Job Object.

    A socket timeout bounds the HTTP exchange, not the DNS lookup, so the round
    runs in a child process that ``run_bounded`` can kill after seven seconds.
    Without it a stuck resolver would stall the monitor forever.
    """
    script = Path(script).resolve()

    def run():
        from campus_process import run_bounded
        return run_bounded([sys.executable, str(script), '_check'], PROBE_TIMEOUT,
                           cwd=str(script.parent)) == 0

    return run


def login_worker(script):
    """Run one browser login in a child process.

    Playwright's close can hang, so the parent's Job Object owns Edge and the
    driver instead of a ``browser.close()`` that may never return. The child is
    killed at the deadline and never touches the user's own Edge.
    """
    script = Path(script).resolve()

    def run(stopped):
        from campus_process import run_bounded
        return run_bounded([sys.executable, str(script), '_login'], LOGIN_TIMEOUT,
                           stopped, str(script.parent)) == 0

    return run


def load(script):
    from platforms.win import browser, credentials, ipc, launcher, wlan
    return Backends(
        name='windows',
        credentials=credentials.CredentialStore(),
        lock=ipc.Mutex(),
        stop=ipc.StopEvent(),
        autostart=launcher.Autostart(),
        wifi=wlan.WinWifi(),
        spawn=launcher.start,
        browser=browser.browser_session,
        probe_runner=probe_runner(script),
        login_worker=login_worker(script),
    )


def running():
    from platforms.win import ipc
    return ipc.running()


def stop_running(timeout=None):
    from platforms.win import ipc
    return ipc.stop_running() if timeout is None else ipc.stop_running(timeout)
