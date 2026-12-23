"""Command line entry point, run by engine/whorl."""

import argparse
import sys

from . import open_view, validate


def main(argv=None):
    parser = argparse.ArgumentParser(prog="whorl", description="Map a codebase, so you can see how it works.")
    commands = parser.add_subparsers(dest="command", required=True, metavar="<command>")
    open_view.add_command(commands)
    validate.add_command(commands)
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows defaults to a code page with no ✓
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
