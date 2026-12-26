"""``whorl draw``: draw what a change does to a function, a loop, a path or who talks to whom, for a pull request."""

import re
import sqlite3
from pathlib import Path

from ..draw.changed import DRAWN, changed_pictures, pair
from ..draw.maps import two_maps
from ..draw.places import cut_down
from ..draw.png import png
from ..draw.svg import draw
from ..draw.words import alt_text, losses, subtitle, title_of
from ..layout.folders import counted
from ..own_folder import make_own_folder
from ..packages import PackagesMissing
from ..platform.draw import LISTED
from ..rules.settings import BadSettings
from ..source.files import NotARepo, repo_root
from .report import tell

MOST = 12
"""How many names are listed."""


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
    try:
        root = repo_root(".")
        maps = two_maps(root, args.compare)
        for line in losses(maps.lost):
            print(f"Say this first: {line}")
        if not args.target:
            _list(maps)
            return 0
        found = _named(maps.after, args.target)
        if len(found) != 1:
            tell(f"{'more than one thing' if found else 'nothing'} is called “{args.target}” in {maps.head[:7]}.")
            _names(maps.after, found)
            return 1
        both = pair(maps, found[0])
        if not both.changes:
            tell(f"{title_of(both)} looks the same since {maps.base[:7]}.")
            return 1
        titles = {side: getattr(args, side) or subtitle(both, maps, side) for side in ("before", "after")}
        titles["title"] = args.title or title_of(both)
        if args.png is not None:
            image = png(draw(both, titles, " · ".join(filter(None, (both.place[0], f"{maps.base[:7]} to {maps.head[:7]}")))), tell)
            if not args.png:
                make_own_folder(root / ".whorl")
            file = Path(args.png or root / ".whorl" / "diagrams" / f"{found[0]}.png")
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(image)
            print(file)
        print(alt_text(both, cut_down(both), titles))
    except (NotARepo, BadSettings, PackagesMissing, OSError, sqlite3.Error) as e:
        tell(e)
        return 1
    return 0


def _named(taken, target):
    """
    Look up a picture.

    Parameters
    ----------
    taken : history.changes.Taken
        The map to look on.
    target : str
        An id,
        a function's name with or without brackets, a path with its method, or a file and a line. The end of a path is enough.

    Returns
    -------
    list of str
        The ids of the pictures it fits. A line gives the loop that starts there, else the smallest function around it.
    """
    drawn = {id: one["graph"] for id, one in taken.pictures.items() if one["graph"]["kind"] in DRAWN}
    if target in drawn:
        return [target]
    if target == "platform":
        return [id for id, graph in drawn.items() if graph["kind"] == "platform" and id != LISTED]
    place = re.fullmatch(r"(.+):(\d+)", target)
    if not place:
        word = target.removesuffix("()").casefold()
        return [id for id, graph in drawn.items() if graph["title"].removesuffix("()").casefold() == word]
    path, line = place[1].removeprefix("./"), int(place[2])
    there = {id: graph for id, graph in drawn.items() if f"/{graph.get('file', '')}".endswith(f"/{path}")}
    loops = [id for id, graph in there.items() if graph["kind"] == "loop" and graph["start_line"] == line]
    around = [
        (graph["end_line"] - graph["start_line"], id)
        for id, graph in there.items()
        if graph["kind"] == "function" and graph["start_line"] <= line <= graph["end_line"]
    ]
    return loops or [id for size, id in around if size == min(around)[0]]


def _list(maps):
    """
    Print what looks different.

    Parameters
    ----------
    maps : draw.maps.Maps
        The two maps.
    """
    changed = changed_pictures(maps)
    if not changed:
        print(f"Nothing looks different since {maps.base[:7]}.")
        return
    print(f"What looks different since {maps.base[:7]}, what Whorl finds something new in first:")
    for id, both in changed[:MOST]:
        print(f"  {counted(both.changes, 'change')}  {title_of(both)}{_at(both.after)}  ({id})")
    if len(changed) > MOST:
        print(f"  … {len(changed) - MOST} more")


def _names(taken, found):
    """
    Print what a name could mean.

    Parameters
    ----------
    taken : history.changes.Taken
        The map.
    found : list of str
        The ids.
    """
    for id in found[:MOST]:
        print(f"  {taken.pictures[id]['graph']['title']}{_at(taken.pictures[id])}")


def _at(picture):
    """
    Say where the code of a picture is.

    Parameters
    ----------
    picture : dict
        The picture.

    Returns
    -------
    str
        Two spaces, the file and the line. Empty for who talks to whom.
    """
    graph = picture["graph"]
    return f"  {graph['seed']}" if "seed" in graph else f"  {graph['file']}:{graph['start_line']}" if "file" in graph else ""
