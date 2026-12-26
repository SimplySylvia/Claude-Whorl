"""``whorl history``: map the commits before the newest one, so that the page can go back to them."""

import gc
import sqlite3
import time

from ..history.background import wanted, work
from ..history.fill import MOST, Busy, fill
from ..packages import PackagesMissing
from ..rules.settings import BadSettings
from ..source.files import NotARepo, repo_root
from .report import count, tell

ENDS = {
    "more": "",
    "first": " That is the whole history of this branch.",
    "shallow": " This copy of the repo has no older ones. `git fetch --unshallow` gets them.",
    "no code": " Before that there was no TypeScript or Python code to map.",
}
"""What to say about where the history starts."""


def add_command(commands):
    """
    Declare ``whorl history`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("history", help="map the commits before the newest one, to go back to them")
    parser.add_argument("folder", nargs="?", default=".", help="any folder in the repo (default: here)")
    parser.add_argument("--commits", type=int, help=f"how many commits to go back (default: what .whorl/config.toml says, else {MOST})")
    parser.add_argument("--background", action="store_true", help="give way to other programs, and stop after 10 minutes")
    parser.set_defaults(run=run)


def run(args):
    """
    Fill in the history, and say how far it is.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when it can't be done, or another process is at it, else 0.
    """
    gc.disable()  # looking for memory to free takes a third of the time, and there is little to find
    began, told = time.perf_counter(), 0.0
    try:
        root = repo_root(args.folder)
        most = max(1, args.commits or wanted(root) or MOST)
        if args.background:
            work(root, most)
            return 0
        for done, of, start in fill(root, most):
            now = time.perf_counter() - began
            if start == "filling" and now - told > 10:
                told = now
                print(f"  {done} of {of} commits", flush=True)
                gc.collect()
    except KeyboardInterrupt:
        print("Stopped. What is done is kept, and the next run goes on from there.")
        return 0
    except (NotARepo, Busy, BadSettings, PackagesMissing, OSError, sqlite3.Error) as e:
        tell(e)
        return 1
    print(f"{count(done, 'commit')} can be looked at ({now:.1f} s).{ENDS[start]}")
    return 0
