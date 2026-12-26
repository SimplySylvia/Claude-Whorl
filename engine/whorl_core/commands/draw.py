"""``whorl draw``: draw what a change does to a function, a loop, a path or who talks to whom, for a pull request."""

import json
import sqlite3
from pathlib import Path

from ..draw.ask import CantDraw, Wanted, answer
from ..draw.proof import PROOF
from ..mapfile.schema import errors
from ..packages import PackagesMissing
from ..rules.settings import BadSettings
from ..source.commits import main_branch
from ..source.files import NotARepo, repo_root
from .report import tell


def add_command(commands):
    """
    Declare ``whorl draw`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("draw", help="draw what a change does to a function, a loop, a path or the whole system")
    parser.add_argument(
        "target",
        nargs="?",
        help="a function, a file and line such as pay.ts:4, a path such as 'POST /pay', a status such as "
        "Order.status, system or platform (default: list what changed)",
    )
    parser.add_argument("--compare", metavar="REF", help="the branch that this one goes into (default: the repo's main branch)")
    parser.add_argument("--png", nargs="?", const="", metavar="FILE", help="write the picture (default: into .whorl/diagrams/)")
    parser.add_argument("--mermaid", action="store_true", help="write it as Mermaid, for where a PNG can't be uploaded")
    parser.add_argument("--title", help="what the picture shows, in a few words")
    parser.add_argument("--before", help="what the first half shows")
    parser.add_argument("--after", help="what the second half shows")
    parser.add_argument("--proof", metavar="FILE", help="add what was measured, checked and expected, from a JSON file (engine/whorl_core/draw/README.md)")
    parser.set_defaults(run=run)


def run(args):
    """
    Compare two commits, and draw one picture or list those that changed.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when there is nothing to draw, or it isn't clear what is meant, else 0.
    """
    form = "png" if args.png is not None else "mermaid" if args.mermaid else ""
    titles = {"title": args.title, "before": args.before, "after": args.after}
    try:
        proof = _read_proof(args.proof) if args.proof else None
        root = repo_root(".")
        print(answer(root, args.compare or main_branch(root), Wanted(args.target or "", form, args.png or "", titles, proof), tell))
    except (CantDraw, NotARepo, BadSettings, PackagesMissing, OSError, sqlite3.Error) as e:
        tell(e)
        return 1
    return 0


def _read_proof(file):
    """
    Read what is known about the change.

    Parameters
    ----------
    file : str
        A JSON file.

    Returns
    -------
    dict
        As `draw.proof.PROOF` has it.

    Raises
    ------
    CantDraw
        When it isn't that.
    """
    try:
        told = json.loads(Path(file).read_text(encoding="utf-8"))
    except ValueError as e:
        raise CantDraw(f"{file} isn't JSON: {e}") from e
    for where, what in errors(told, PROOF):
        raise CantDraw(f"{file}: {where or 'it'} {what}")
    return told
