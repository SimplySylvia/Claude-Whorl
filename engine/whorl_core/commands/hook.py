"""``whorl hook``: answer one of Claude Code's hooks."""

import json
import sqlite3
import sys

from ..packages import PackagesMissing
from ..rules.dismissed import BadDismissal
from ..rules.settings import BadSettings
from ..session import moments
from ..source.files import NotARepo
from .report import tell

MOMENTS = {"start": moments.start, "look": moments.look, "edit": moments.edit, "stop": moments.stop, "cite": moments.cite}
"""What each moment does."""


def add_command(commands):
    """
    Declare ``whorl hook`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("hook", help="answer one of Claude Code's hooks (the plugin runs this)")
    parser.add_argument("moment", choices=MOMENTS, help="what just happened")
    parser.set_defaults(run=run)


def run(args):
    """
    Read what the hook is given, and print its answer if there is one.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when Whorl can't look, else 0. The scripts in ``hooks/`` never pass a 1 on.
    """
    try:
        answer = MOMENTS[args.moment](json.loads(sys.stdin.buffer.read()))
    except (NotARepo, BadSettings, BadDismissal, PackagesMissing, OSError, ValueError, KeyError, sqlite3.Error) as e:
        tell(repr(e))
        return 1
    if answer:
        print(json.dumps(answer))
    return 0
