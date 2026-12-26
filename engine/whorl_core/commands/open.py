"""``whorl open``: put the viewer and the map in .whorl/view/ and open it in the browser."""

import sys
from pathlib import Path

from ..history import background
from ..mapfile.find import find
from ..mapfile.load import load
from ..page import browser
from ..page.write import write_view
from ..source.commits import describe
from ..source.files import NotARepo
from . import report

SAMPLE = Path(__file__).resolve().parents[3] / "fixtures" / "shopfront"

MAX_MATCHES = 8


def add_command(commands):
    """
    Declare ``whorl open`` and its options.

    Parameters
    ----------
    commands : argparse._SubParsersAction
        The command list of the ``whorl`` parser.
    """
    parser = commands.add_parser("open", help="open the map in the browser")
    parser.add_argument("target", nargs="*", help="a box, picture, layer or finding to start at, by id or name")
    parser.add_argument("--folder", default=".whorl", help="where the map is (default: .whorl)")
    parser.add_argument("--sample", action="store_true", help="open Whorl's sample app instead of this repo's map")
    parser.add_argument("--no-browser", action="store_true", help="write the page and print its path")
    parser.set_defaults(run=run)


def run(args):
    """
    Write the page, open it and say where it is.

    Parameters
    ----------
    args : argparse.Namespace
        The options declared in `add_command`.

    Returns
    -------
    int
        1 when the map is broken or the target names nothing or several things, else 0.

    Notes
    -----
    The commits before the newest one are mapped in the background, for the page's timeline.

    A repo with no map yet gets the sample app, and is told so. A browser that won't open isn't a failure: the page is
    there, and its path is printed.
    """
    folder = Path(args.folder)
    has_map = (folder / "graph.json").exists() and not args.sample
    graph, findings, checked = load(folder if has_map else SAMPLE)
    if report.report_first(checked):
        return 1

    target, at = " ".join(args.target).strip(), None
    if target:
        matches = find(target, graph, findings)
        if len(matches) != 1:
            _report_unclear(target, matches)
            return 1
        at = matches[0]

    page = write_view(folder, graph, findings, at, _commit(folder, graph)).resolve()
    if has_map and "commit" in graph["app"]:
        background.start(folder.resolve().parent)
    if args.sample:
        print("Whorl's sample app, Shopfront.")
    elif not has_map:
        print("This repo has no map yet, so this is Whorl's sample app, Shopfront.")
    opened = not args.no_browser and browser.launch(page)
    print(f"{'Opened' if opened else 'Open this in a browser:'} {page}")
    print(f"  {report.summary(graph, findings)}{f', starting at {at}' if at else ''}")
    return 0


def _commit(folder, graph):
    """
    Describe the commit a map is of.

    Parameters
    ----------
    folder : pathlib.Path
        The ``.whorl`` folder.
    graph : dict
        The parsed graph.json.

    Returns
    -------
    dict or None
        As `source.commits.describe` gives it, or None when the map names no commit or git doesn't have it.
    """
    try:
        return describe(folder.resolve().parent, graph["app"]["commit"]) if "commit" in graph["app"] else None
    except NotARepo:
        return None


def _report_unclear(target, matches):
    """
    Say that a name fits nothing on the map, or list what it could mean.

    Parameters
    ----------
    target : str
        The name as it was typed.
    matches : list of str
        Ids of everything it fits.
    """
    print(f"whorl: {'more than one thing' if matches else 'nothing'} on this map is called “{target}”.", file=sys.stderr)
    for match in matches[:MAX_MATCHES]:
        print(f"    {match}", file=sys.stderr)
    if len(matches) > MAX_MATCHES:
        print(f"    … {len(matches) - MAX_MATCHES} more", file=sys.stderr)
