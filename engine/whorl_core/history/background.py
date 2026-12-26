"""Fill in the history without anybody waiting for it: in a process of its own, which gives way to all others."""

import contextlib
import gc
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from ..rules.settings import PLACE, BadSettings, read_file
from ..source.commits import is_midway, newest_commit
from .fill import MOST, Busy, fill

SWITCH = "WHORL_HISTORY"
"""With ``off`` in this environment variable no such process is started, whatever the settings say."""

LONGEST_S = 600
"""How long it goes on at most. The next one goes on from there."""


def wanted(root):
    """
    Read how many commits a team wants to go back.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    int
        ``commits`` in the section ``[history]`` of the settings, else `fill.MOST`. With 0, nothing is filled in by itself.

    Raises
    ------
    BadSettings
        When it isn't a number, or the section has something else.
    """
    section = read_file(root).get("history", {})
    if not isinstance(section, dict) or set(section) - {"commits"}:
        raise BadSettings(f"{PLACE}: history must be a section, [history], with only commits in it")
    commits = section.get("commits", MOST)
    if type(commits) is not int or commits < 0:
        raise BadSettings(f"{PLACE}: history.commits is {commits!r}, and must be a number, or 0 to leave the past alone")
    return commits


def start(root):
    """
    Start filling in the history, and don't wait.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    bool
        Whether a process was started. It ends at once when another one is at it, or nothing is missing.
    """
    with contextlib.suppress(BadSettings, OSError):
        if os.environ.get(SWITCH) == "off" or not wanted(root):
            return False
        # The process outlives this one, and the hook or terminal that this one runs in.
        apart = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {"start_new_session": True}
        subprocess.Popen(
            [sys.executable, "-P", "-m", "whorl_core", "history", "--background", str(root)],
            cwd=tempfile.gettempdir(), env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[2])},
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **apart,
        )
        return True
    return False


def work(root, most, longest=LONGEST_S):
    """
    Fill in the history as the process that `start` made.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    most : int
        How many commits to go back.
    longest : float, optional
        After how many seconds to stop.

    Notes
    -----
    A new commit goes before the older ones, so the walk begins again when there is one. The process that the new commit
    started has ended by then, since this one was there. That is why it looks for one last time when it is done.
    """
    _give_way()
    until = time.monotonic() + longest
    while _walk(root, most, until):
        pass


def _walk(root, most, until):
    """
    Walk back until the end, a new commit or the time is up.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    most : int
        How many commits to go back.
    until : float
        When to stop, on the clock of `time.monotonic`.

    Returns
    -------
    bool
        Whether there is a new commit to start from.
    """
    newest = newest_commit(root)
    try:
        with contextlib.closing(fill(root, most)) as walk:
            for _ in walk:
                gc.collect()
                if time.monotonic() > until:
                    return False
                if _has_moved(root, newest):
                    return True
    except Busy:
        return False
    return _has_moved(root, newest)


def _has_moved(root, newest):
    """
    Tell whether the repo is at another commit, to stay.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    newest : str or None
        The commit it was at.

    Returns
    -------
    bool
        False also in the middle of a rebase, which goes through many.
    """
    return newest_commit(root) != newest and not is_midway(root)


def _give_way():
    """Let every other program go first, and clean up when the system asks to stop."""
    signal.signal(signal.SIGTERM, lambda *_: sys.exit())  # what is open is closed, and the copy of the repo deleted
    if sys.platform == "win32":
        import ctypes

        below_normal = 0x4000
        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), below_normal)  # -1 is this process
    else:
        os.nice(15)
