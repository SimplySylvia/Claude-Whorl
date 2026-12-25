"""``whorl serve``: answer Claude's questions about a repo's map."""

import json
import os
import sys
from pathlib import Path

from ..serve.protocol import Server
from ..serve.tool import Map
from ..serve.tools import TOOLS
from .report import tell

MANIFEST = Path(__file__).resolve().parents[3] / ".claude-plugin" / "plugin.json"
"""Where Whorl's version is."""


def add_command(commands):
    """
    Declare ``whorl serve`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("serve", help="answer questions about a repo's map, for Claude Code to start (MCP over stdio)")
    parser.add_argument("folder", nargs="?", help="any folder in the repo (default: the project Claude Code has open, or here)")
    parser.set_defaults(run=run)


def run(args):
    """
    Answer questions until the other side goes.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        Always 0. A question without an answer is told to the one who asked.
    """
    folder = args.folder or os.environ.get("CLAUDE_PROJECT_DIR") or "."
    version = json.loads(MANIFEST.read_text(encoding="utf-8"))["version"]
    server = Server(TOOLS, Map(folder, tell), version)
    try:
        server.run(sys.stdin.buffer, sys.stdout.buffer)
    except (KeyboardInterrupt, BrokenPipeError):  # the session ended
        sys.stdout = None
    return 0
