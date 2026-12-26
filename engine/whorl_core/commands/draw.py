"""``whorl draw``: draw what a change does to a function, a loop, a path or who talks to whom, for a pull request."""

import sqlite3

from ..draw.ask import CantDraw, Wanted, answer
from ..packages import PackagesMissing
from ..rules.settings import BadSettings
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
        help="a function, a file and line such as pay.ts:4, a path such as 'POST /pay', system or platform (default: list what changed)",
    )
    parser.add_argument("--compare", required=True, metavar="REF", help="the branch that this one goes into, such as main")
    parser.add_argument("--png", nargs="?", const="", metavar="FILE", help="write the picture (default: into .whorl/diagrams/)")
    parser.add_argument("--mermaid", action="store_true", help="write it as Mermaid, for where a PNG can't be uploaded")
    parser.add_argument("--title", help="what the picture shows, in a few words")
    parser.add_argument("--before", help="what the first half shows")
    parser.add_argument("--after", help="what the second half shows")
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
        print(answer(repo_root("."), args.compare, Wanted(args.target or "", form, args.png or "", titles), tell))
    except (CantDraw, NotARepo, BadSettings, PackagesMissing, OSError, sqlite3.Error) as e:
        tell(e)
        return 1
    return 0
