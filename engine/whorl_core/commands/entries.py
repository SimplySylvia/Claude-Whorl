"""``whorl entries``: list where work enters an app."""

import sqlite3

from ..entries.find import entries
from ..packages import PackagesMissing
from ..source.files import NotARepo, repo_root
from ..store.update import update
from .report import count, tell


def add_command(commands):
    """
    Declare ``whorl entries`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("entries", help="list where work enters an app, such as its web routes")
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
        print(f"{entry.method:<7} {entry.path}  {entry.file}:{entry.line}")
    unknown = sum(not entry.runs for entry in found)
    print(count(len(found), "web route") + (f", {unknown} with a handler that couldn't be followed" if unknown else ""))
    return 0
