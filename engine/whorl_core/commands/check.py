"""``whorl check``: bring the map up to date and say which problems the rules find on it."""

import sqlite3

from ..packages import PackagesMissing
from ..rules.run import check
from ..rules.settings import BadSettings, read_settings
from ..source.files import NotARepo, repo_root
from ..store.update import update
from .report import SAID, count, tell


def add_command(commands):
    """
    Declare ``whorl check`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("check", help="say which problems there are on a repo's map")
    parser.add_argument("folder", nargs="?", default=".", help="any folder in the repo (default: here)")
    parser.set_defaults(run=run)


def run(args):
    """
    Update the map, run the rules and print what they find.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when the map can't be made, else 0. A finding is not a failure.
    """
    try:
        root = repo_root(args.folder)
        wanted = read_settings(root)
        db = update(root, tell).db
        found = check(db, wanted)
    except (NotARepo, BadSettings, PackagesMissing, OSError, sqlite3.Error) as e:
        tell(e)
        return 1
    [loops] = db.execute("SELECT count(*) FROM loops").fetchone()
    db.close()
    off = f" ({count(len(wanted) - len(found['rules']), 'rule')} off)" if len(found["rules"]) < len(wanted) else ""
    print(f"{count(len(found['findings']), 'finding')} from {count(len(found['rules']), 'rule')} on {count(loops, 'loop')}{off}")
    for finding in found["findings"]:
        _print(finding, found["rules"][finding["rule"]]["limits"])
    return 0


def _print(finding, limits):
    """
    Print one finding: where it is, what was seen, and why it might be wrong.

    Parameters
    ----------
    finding : dict
        The finding, as findings.json holds it.
    limits : list of str
        The rule's limits.
    """
    print(f"\n{SAID[finding['severity']]}  {finding['title']}  {finding['at']}  ({finding['rule']}, {finding['id']})")
    for number, step in enumerate(finding["path"], 1):
        print(f"  {number}. {step['text']}")
    for limit in limits:
        print(f"  Might be wrong: {limit}")
