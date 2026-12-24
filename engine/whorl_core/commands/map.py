"""``whorl map``: connect a repo's code into a map, or bring the map up to date."""

import sqlite3
import time

from ..packages import PackagesMissing
from ..source.files import NotARepo, repo_root
from ..store.update import update
from .report import count, tell


def add_command(commands):
    """
    Declare ``whorl map`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("map", help="connect a repo's code into a map, or bring the map up to date")
    parser.add_argument("folder", nargs="?", default=".", help="any folder in the repo (default: here)")
    parser.set_defaults(run=run)


def run(args):
    """
    Update the map and print what it holds.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when the map can't be made, else 0.
    """
    began = time.perf_counter()
    try:
        done = update(repo_root(args.folder), tell)
    except (NotARepo, PackagesMissing, OSError, sqlite3.Error) as e:
        tell(e)
        return 1
    for line in _summary(done.db):
        print(line)
    print(f"  {count(done.joined, 'file')} worked out, {done.read} read, in {time.perf_counter() - began:.1f} s")
    done.db.close()
    return 0


def _summary(db):
    """
    Say what the map holds.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    list of str
        The lines.
    """
    [files] = db.execute("SELECT count(*) FROM files WHERE kind != 'settings'").fetchone()
    [functions] = db.execute("SELECT count(*) FROM nodes WHERE name != '<file>'").fetchone()
    leads = dict(db.execute("SELECT leads, count(*) FROM calls GROUP BY leads"))
    kinds = db.execute("SELECT kind, count(*) FROM loops GROUP BY kind ORDER BY count(*) DESC, kind").fetchall()
    known, outside = leads.get("function", 0), leads.get("package", 0) + leads.get("builtin", 0)
    unknown = leads.get("value", 0) + leads.get("unresolved", 0)
    followed = f"{known} to a function here, {outside} to code outside the repo, {unknown} unresolved"
    loops = ", ".join(f"{number} {kind}" for kind, number in kinds)
    return [
        f"{count(files, 'file')}, {count(functions, 'function')}",
        f"{count(sum(leads.values()), 'call')}: {followed}",
        f"{count(sum(number for _, number in kinds), 'loop')}{': ' if loops else ''}{loops}",
    ]
