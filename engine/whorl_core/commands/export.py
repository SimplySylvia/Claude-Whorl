"""``whorl export``: bring the map up to date and write it to graph.json and findings.json."""

import sqlite3

from ..export.graph import build_graph
from ..export.write import write_map
from ..packages import PackagesMissing
from ..rules.dismissed import BadDismissal, read_dismissed
from ..rules.run import check
from ..rules.settings import BadSettings, read_settings
from ..source.files import NotARepo, repo_root
from ..store.update import update
from .report import SAID, count, summary, tell

MOST_FINDINGS = 5
"""How many findings are named. The page and ``whorl check`` have them all."""


def add_command(commands):
    """
    Declare ``whorl export`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("export", help="write a repo's map and its findings to graph.json and findings.json")
    parser.add_argument("folder", nargs="?", default=".", help="any folder in the repo (default: here)")
    parser.set_defaults(run=run)


def run(args):
    """
    Update the map, run the rules, write both files and name the worst findings.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when the map can't be made or written, or there is nothing to put on it, else 0.
    """
    try:
        root = repo_root(args.folder)
        wanted, dismissed = read_settings(root), read_dismissed(root)
        db = update(root, tell).db
        graph, findings = build_graph(db, root), check(db, wanted, dismissed)
        db.close()
        if not graph["graphs"]:
            tell("there is no TypeScript code here to map")
            return 1
        write_map(root / ".whorl", graph, findings)
    except (NotARepo, BadSettings, BadDismissal, PackagesMissing, OSError, sqlite3.Error) as e:
        tell(e)
        return 1
    print(summary(graph, findings))
    print(f"  {root / '.whorl' / 'graph.json'}")
    print(f"  {root / '.whorl' / 'findings.json'}")
    _print_worst([finding for finding in findings["findings"] if finding["status"] == "open"])
    return 0


def _print_worst(findings):
    """
    Name the worst findings, one line each, and count the others.

    Parameters
    ----------
    findings : list of dict
        The open findings, as findings.json holds them.
    """
    ranked = sorted(findings, key=lambda finding: list(SAID).index(finding["severity"]))
    if ranked:
        print()
    for finding in ranked[:MOST_FINDINGS]:
        print(f"{SAID[finding['severity']]}  {finding['title']}  {finding['at']}  ({finding['rule']}, {finding['id']})")
    if len(ranked) > MOST_FINDINGS:
        print(f"… and {count(len(ranked) - MOST_FINDINGS, 'more finding')}")
