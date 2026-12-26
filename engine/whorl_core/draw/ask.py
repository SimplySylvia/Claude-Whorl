"""Answer what a change looks like: the changes that are worth a picture, or one of them as a PNG, as Mermaid or in words."""

import re
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple

from ..own_folder import make_own_folder
from ..platform.draw import LISTED
from .changed import DRAWN, changed_pictures, pair
from .maps import two_maps
from .mermaid import mermaid
from .places import cut_down
from .png import png
from .proof import columns_of, in_words
from .svg import draw
from .words import alt_text, losses, subtitle, title_of
from .worth import sort

MOST = 12
"""How many changes or names are listed."""


class CantDraw(Exception):
    """There is no such picture, or nothing on it changed. The message says so, in words for a person."""


class Wanted(NamedTuple):
    """
    What is asked for.

    Attributes
    ----------
    target : str
        What to draw, as `named` takes it. Empty to list what changed.
    form : str
        ``png``, ``mermaid``, or empty for words alone.
    file : str
        Where the PNG goes. Empty for the ``.whorl`` folder.
    titles : dict of str to str
        The words above it: ``title``, ``before`` and ``after``. The script has its own for those that are missing or empty.
    proof : dict or None
        What else is known about the change, as `proof.PROOF` has it. None for a picture without the three columns.
    """

    target: str = ""
    form: str = ""
    file: str = ""
    titles: dict = MappingProxyType({})
    proof: dict = None


def answer(root, ref, wanted, tell=lambda message: None):
    """
    Compare the newest commit with another branch, and draw or list what changed.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    ref : str
        The other branch.
    wanted : Wanted
        What is asked for.
    tell : collections.abc.Callable, optional
        Called with a line for the person before something is downloaded.

    Returns
    -------
    str
        First what the change would delete, then the list, or the picture's file or Mermaid and its words.

    Raises
    ------
    CantDraw
        When there is nothing to draw, or it isn't clear what is meant.
    """
    maps = two_maps(root, ref, bool(wanted.proof and wanted.proof.get("private")))
    first = [f"Say this first: {line}" for line in losses(maps.lost)]
    if not wanted.target:
        return "\n".join([*first, *_listed(maps)])
    found = named(maps.after, wanted.target)
    if len(found) != 1:
        names = [f"  {maps.after.pictures[id]['graph']['title']}{_at(maps.after.pictures[id])}" for id in found[:MOST]]
        many = "more than one thing" if found else "nothing"
        raise CantDraw("\n".join([f"{many} is called “{wanted.target}” in {maps.head[:7]}.", *names]))
    both = pair(maps, found[0])
    if not both.changes:
        raise CantDraw(f"{title_of(both)} looks the same since {maps.base[:7]}.")
    titles = {side: wanted.titles.get(side) or subtitle(both, maps, side) for side in ("before", "after")}
    titles["title"] = wanted.titles.get("title") or title_of(both)
    proof = columns_of(both, maps.numbers, wanted.proof) if wanted.proof else []
    drawn = []
    if wanted.form == "png":
        foot = " · ".join(filter(None, (both.place[0], f"{maps.base[:7]} to {maps.head[:7]}")))
        image = png(draw(both, titles, foot, proof), tell)
        if not wanted.file:
            make_own_folder(root / ".whorl")
        file = Path(wanted.file or root / ".whorl" / "diagrams" / f"{found[0]}.png")
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(image)
        drawn = [str(file)]
    elif wanted.form == "mermaid":
        drawn = ["```mermaid", mermaid(both, titles), "```"]
        drawn += [f"- **{title}:** {said}" for title, said in in_words(proof)]
    alt = [alt_text(both, cut_down(both), titles), *(f"{title}: {said}" for title, said in in_words(proof))]
    return "\n".join([*first, *drawn, " ".join(alt)])


def named(taken, target):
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


def _listed(maps):
    """
    List what looks different.

    Parameters
    ----------
    maps : maps.Maps
        The two maps.

    Returns
    -------
    list of str
        The lines.
    """
    worth, rest = sort(changed_pictures(maps), maps)
    since = f"since {maps.base[:7]}"
    if not worth and not rest:
        return [f"Nothing looks different {since}."]
    lines = [f"Worth a picture {since}, the best first:" if worth else f"Nothing {since} needs a picture."]
    lines += [f"  {title_of(both)}{_at(both.after)}  ({id}): {reason}" for id, both, reason in worth[:MOST]]
    lines += [f"  … {len(worth) - MOST} more"] if len(worth) > MOST else []
    if rest:
        lines += [
            "Smaller changes, which words can tell:",
            *(f"  {title_of(both)}{_at(both.after)}  ({id})" for id, both in rest[:MOST]),
        ]
        lines += [f"  … {len(rest) - MOST} more"] if len(rest) > MOST else []
    return lines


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
