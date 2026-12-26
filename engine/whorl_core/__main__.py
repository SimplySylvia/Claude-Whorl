"""The command line entry point, run by engine/whorl."""

import argparse
import sys

from .commands import check as check_command
from .commands import dismiss as dismiss_command
from .commands import draw as draw_command
from .commands import entries as entries_command
from .commands import export as export_command
from .commands import facts as facts_command
from .commands import history as history_command
from .commands import hook as hook_command
from .commands import ingest as ingest_command
from .commands import map as map_command
from .commands import open as open_command
from .commands import platform as platform_command
from .commands import rules as rules_command
from .commands import scan as scan_command
from .commands import serve as serve_command
from .commands import validate as validate_command
from .commands import watch as watch_command

COMMANDS = (
    map_command, entries_command, platform_command, check_command, dismiss_command, rules_command, export_command, open_command, watch_command,
    history_command, draw_command, ingest_command, scan_command,
    serve_command, hook_command, facts_command, validate_command,
)


def main(argv=None):
    """
    Read the command line and run the command it names.

    Parameters
    ----------
    argv : list of str, optional
        The words after ``whorl``. By default, the ones this process was started with.

    Returns
    -------
    int
        The exit code: 0 when the command did what was asked, 1 when it says why it didn't.
    """
    parser = argparse.ArgumentParser(prog="whorl", description="Map a codebase, so you can see how it works.")
    commands = parser.add_subparsers(dest="command", required=True, metavar="<command>")
    for command in COMMANDS:
        command.add_command(commands)
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows defaults to a code page with no ✓
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
