"""``whorl entries``: list where work enters an app."""

import sqlite3
from collections import Counter

from ..entries.find import entries
from ..packages import PackagesMissing
from ..source.files import NotARepo, repo_root
from ..store.update import update
from .report import count, tell

WORDS = {"route": "web route", "queue": "queue worker", "timer": "timed job"}
"""What each kind of entry is called."""


def add_command(commands):
    """
    Declare ``whorl entries`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("entries", help="list where work enters an app, such as its web routes and queue workers")
    parser.add_argument("folder", nargs="?", default=".", help="any folder in the repo (default: here)")
    parser.set_defaults(run=run)


def run(args):
    """
    Bring the map up to date and print each entry with its place in the code.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when the map can't be made, else 0.
    """
    try:
        db = update(repo_root(args.folder), tell).db
    except (NotARepo, PackagesMissing, OSError, sqlite3.Error) as e:
        tell(e)
        return 1
    found = entries(db)
    db.close()
    for entry in found:
        what = f"{entry.method:<7} {entry.path}" if entry.kind == "route" else f"{entry.kind:<7} {entry.path} {entry.method}".rstrip()
        print(f"{what}  {entry.file}:{entry.line}")
    kinds, unknown = Counter(entry.kind for entry in found), sum(not entry.runs for entry in found)
    print(", ".join(count(kinds[kind], word) for kind, word in WORDS.items() if kinds[kind] or kind == "route"))
    if unknown:
        print(f"{unknown} of them with a handler that couldn't be followed")
    return 0
