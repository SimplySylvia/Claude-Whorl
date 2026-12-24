"""``whorl dismiss`` and ``whorl restore``: say that a finding is wrong or meant, or take that back."""

import sqlite3

from ..packages import PackagesMissing
from ..rules.dismissed import PLACE, REASONS, BadDismissal, dismiss, restore
from ..rules.run import check
from ..rules.settings import BadSettings, read_settings
from ..source.files import NotARepo, repo_root, who
from ..store.update import update
from .report import tell


def add_command(commands):
    """
    Declare ``whorl dismiss`` and ``whorl restore``, with their options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("dismiss", help="say that a finding is wrong or meant, so it stays away")
    parser.add_argument("finding", help="its id, as whorl check prints it")
    parser.add_argument("--reason", choices=REASONS, required=True, help="why")
    parser.add_argument("--note", default="", help="more about it. Needed when the reason is other")
    parser.add_argument("--repo", default=".", metavar="FOLDER", help="any folder in the repo (default: here)")
    parser.set_defaults(run=run)
    parser = commands.add_parser("restore", help="take back a dismissal")
    parser.add_argument("finding", help="its id")
    parser.add_argument("--repo", default=".", metavar="FOLDER", help="any folder in the repo (default: here)")
    parser.set_defaults(run=run_restore)


def run(args):
    """
    Dismiss a finding that is on the map now.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when there is no such finding or it can't be written down, else 0.
    """
    try:
        root = repo_root(args.repo)
        db = update(root, tell).db
        found = check(db, read_settings(root))["findings"]
        db.close()
        finding = next((one for one in found if one["id"] == args.finding), None)
        if finding is None:
            raise BadDismissal(f"There is no finding {args.finding} now. whorl check lists them")
        dismiss(root, finding, args.reason, args.note, who(root))
    except (NotARepo, BadSettings, BadDismissal, PackagesMissing, OSError, sqlite3.Error) as e:
        tell(e)
        return 1
    print(f"Dismissed: {finding['title']}, {finding['at']}. It comes back if the code of that loop changes.")
    print(f"Kept in {PLACE}. Commit it, so it is dismissed for the whole team.")
    return 0


def run_restore(args):
    """
    Take a dismissal back.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when the finding isn't dismissed, else 0.
    """
    try:
        restore(repo_root(args.repo), args.finding)
    except (NotARepo, BadDismissal, OSError) as e:
        tell(e)
        return 1
    print(f"{args.finding} is open again.")
    return 0
