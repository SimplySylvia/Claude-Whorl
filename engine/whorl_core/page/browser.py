"""Open a file in the person's browser, on any system."""

import os
import shutil
import subprocess
import sys

TIMEOUT_S = 20


def opener():
    """
    Find the command that opens a file in the browser here.

    Returns
    -------
    list of str or None
        The command and its first arguments, or None where there is no screen or no such command. ``WHORL_OPENER``
        in the environment wins over all of them.
    """
    if os.environ.get("WHORL_OPENER"):
        return [os.environ["WHORL_OPENER"]]
    if sys.platform == "darwin":
        return ["open"]
    if sys.platform == "win32":
        return ["cmd", "/c", "start", ""]
    has_screen = os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    for name in ("wslview", "xdg-open"):
        if shutil.which(name) and (has_screen or name == "wslview"):
            return [name]
    return None


def launch(page):
    """
    Open a page in the browser.

    Parameters
    ----------
    page : pathlib.Path
        The file to open.

    Returns
    -------
    bool
        Whether a browser took it. False is no error: the caller prints the path instead.
    """
    command = opener()
    if not command:
        return False
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    try:
        return subprocess.run([*command, str(page)], timeout=TIMEOUT_S, **quiet).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False
