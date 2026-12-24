"""``whorl check``: bring the map up to date and say which problems the rules find on it."""

import sqlite3

from ..packages import PackagesMissing
from ..rules.dismissed import REASONS, BadDismissal, read_dismissed
from ..rules.registry import RULES
from ..rules.run import check, notes_without_effect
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
    parser.add_argument("--all", action="store_true", help="show the dismissed ones too")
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
        dismissed = read_dismissed(root)
        found = check(db, wanted, dismissed)
    except (NotARepo, BadSettings, BadDismissal, PackagesMissing, OSError, sqlite3.Error) as e:
        tell(e)
        return 1
    [loops] = db.execute("SELECT count(*) FROM loops").fetchone()
    unused = notes_without_effect(db)
    db.close()
    still = [finding for finding in found["findings"] if finding["status"] == "open"]
    off = sum(rule.on and not wanted[rule.id].on for rule in RULES)
    gone = len(found["findings"]) - len(still)
    aside = [f"{count(off, 'rule')} off"] * bool(off) + [f"{gone} dismissed"] * bool(gone)
    said = f"{count(len(still), 'finding')} from {count(len(found['rules']), 'rule')} on {count(loops, 'loop')}"
    print(said + (f" ({', '.join(aside)})" if aside else ""))
    for finding in found["findings"] if args.all else still:
        _print(finding, found["rules"][finding["rule"]]["limits"], dismissed)
    if unused:
        print("\nNotes in the code to look at:", *unused, sep="\n  ")
    return 0


def _print(finding, limits, dismissed):
    """
    Print one finding: where it is, what was seen, and why it might be wrong.

    Parameters
    ----------
    finding : dict
        The finding, as findings.json holds it.
    limits : list of str
        The rule's limits.
    dismissed : dict of str to dict
        What the team dismissed, by the finding's id.
    """
    print(f"\n{SAID[finding['severity']]}  {finding['title']}  {finding['at']}  ({finding['rule']}, {finding['id']})")
    for number, step in enumerate(finding["path"], 1):
        print(f"  {number}. {step['text']}")
    for limit in limits:
        print(f"  Might be wrong: {limit}")
    if finding["status"] == "dismissed":
        said = finding["dismiss"]
        print(f"  Dismissed by {said['by']}: {said['reason']}" + (f". {said['note']}" if said["note"] else ""))
        return
    for said in dismissed.values():
        if (said["rule"], said["loop"]) == (finding["rule"], finding["stack"][-1]["graph"]):
            note = f" ({said['note']})" if said["note"] else ""
            before = f"Dismissed before by {said['by']} as {REASONS[said['reason']]}{note}"
            print(f"  {before}, and its code has changed since.")
