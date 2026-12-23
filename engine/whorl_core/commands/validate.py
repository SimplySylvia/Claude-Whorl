"""``whorl validate``: check graph.json and findings.json before anything draws them."""

from ..mapfile.load import load
from . import report


def add_command(commands):
    """
    Declare ``whorl validate`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("validate", help="check graph.json and findings.json in a folder")
    parser.add_argument("folder", nargs="?", default=".whorl", help="default: .whorl")
    parser.set_defaults(run=run)


def run(args):
    """
    Check both files and print a line for each, then what the map holds.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when a file is missing or broken, else 0.
    """
    graph, findings, checked = load(args.folder)
    for name, problems in checked:
        if not problems:
            print(f"✓ {name}")
    if report.report_first(checked):
        return 1
    print(f"  {report.summary(graph, findings)}")
    return 0
