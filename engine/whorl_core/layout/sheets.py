"""Draw a list of things and the calls between them, on as many pictures as it takes."""

from collections import Counter
from typing import NamedTuple

from .arrange import arrange
from .words import Ids

MOST_BOXES = 40
"""How many boxes one picture holds. About as many as a person can take in at once (PRD.md)."""

MOST_WIRES = 1.5
"""How many wires a picture holds for each of its boxes. With more, no single one can be followed."""


class Thing(NamedTuple):
    """
    Something that gets a box: a folder, a file or a function.

    Attributes
    ----------
    key : str
        What `links` calls it.
    first : int
        Which come first when there is no room for all: 0 before 1.
    box : dict
        The box, without an id and a place.
    """

    key: str
    first: int
    box: dict


def draw_sheets(graph, things, links, notes=(), more=None, wire="call"):
    """
    Draw some things and the calls between them.

    Parameters
    ----------
    graph : dict
        The picture's record, as graph.json holds it.
    things : list of Thing
        The things, in the order a person would look for them.
    links : dict of tuple of (str, str) to int
        How many calls lead from one thing to another.
    notes : iterable of str, optional
        What to say about the picture.
    more : tuple of (str, str), optional
        The kind of the box that opens the next picture, and what it says about the things there. By default, the picture's own
        kind, and that they have fewer calls.
    wire : str, optional
        The kind of the wires.

    Returns
    -------
    list of dict
        The pictures. When there are too many things, a box on each picture opens the next one, so that nothing is out of
        reach. What isn't drawn is counted in the picture's ``note``.
    """
    pictures, number = [], 1
    kind, about = more or (graph["kind"], "with fewer calls to and from the others")
    while True:
        shown, rest = _fitted(things, links)
        sheet = dict(graph)
        if number > 1:
            sheet.update(id=_sheet_id(graph, number), title=f"{graph['title']} · {len(things)} more")
        last = None
        if rest:
            box = {"kind": kind, "label": f"{len(rest)} more", "sub": about}
            last = Thing("", 1, {**box, "opens": [_sheet_id(graph, number + 1)]})
        pictures.append(_draw(sheet, shown, rest, last, links, notes, wire))
        if not rest:
            return pictures
        things, number = rest, number + 1


def _sheet_id(graph, number):
    """
    Name one of the pictures of a long list.

    Parameters
    ----------
    graph : dict
        The first picture's record.
    number : int
        Which one it is, from 1.

    Returns
    -------
    str
        Its id.
    """
    return graph["id"] if number == 1 else f"{graph['id']}~{number}"


def _fitted(things, links):
    """
    Choose what goes on this picture.

    Parameters
    ----------
    things : list of Thing
        The things.
    links : dict of tuple of (str, str) to int
        How many calls lead from one to another.

    Returns
    -------
    shown : list of Thing
        The ones on this picture, which are those with the most calls, in the same order.
    rest : list of Thing
        The ones that have to wait, in the same order.
    """
    if len(things) <= MOST_BOXES:
        return things, []
    here, busy = {thing.key for thing in things}, Counter()
    for pair, count in links.items():
        if here.issuperset(pair):
            for key in pair:
                busy[key] += count
    ranked = sorted(things, key=lambda thing: (thing.first, -busy[thing.key]))
    chosen = {thing.key for thing in ranked[: MOST_BOXES - 1]}
    return [thing for thing in things if thing.key in chosen], [thing for thing in things if thing.key not in chosen]


def _draw(graph, shown, rest, more, links, notes, wire):
    """
    Draw one picture.

    Parameters
    ----------
    graph : dict
        Its record.
    shown, rest : list of Thing
        What is on it, and what is on the pictures after it.
    more : Thing or None
        The box that opens the next picture.
    links : dict of tuple of (str, str) to int
        How many calls lead from one thing to another.
    notes : iterable of str
        What to say about it.
    wire : str
        The kind of its wires.

    Returns
    -------
    dict
        ``graph``, ``nodes`` and ``edges``, as graph.json holds them.
    """
    stands_for = {thing.key: thing.key for thing in shown} | {thing.key: more.key for thing in rest}
    between = Counter()
    for (start, end), count in links.items():
        if start in stands_for and end in stands_for and stands_for[start] != stands_for[end]:
            between[stands_for[start], stands_for[end]] += count
    things = [*shown, more] if more else shown
    wires = _strongest(between, int(MOST_WIRES * len(things)))
    ids, names = Ids(graph["id"]), {}
    for thing in things:
        names[thing.key] = ids.new(thing.box["label"])
    places = arrange([thing.key for thing in things], wires)
    nodes = []
    for thing in things:
        column, row = places[thing.key]
        nodes.append({"id": names[thing.key], **thing.box, "pos": {"x": column, "y": row}})
    edges = [
        {"from": names[start], "to": names[end], "kind": wire, "source": "static", "count": between[start, end]}
        for start, end in wires
    ]
    left_out = len(between) - len(wires)
    notes = [*notes, *([f"{left_out} weaker link{'s' if left_out > 1 else ''} not drawn"] if left_out else [])]
    if notes:
        graph = {**graph, "note": " · ".join(notes)}
    return {"graph": graph, "nodes": nodes, "edges": edges}


def _strongest(between, most):
    """
    Choose the wires to draw.

    Parameters
    ----------
    between : dict of tuple of (str, str) to int
        How many calls there are from one box to another.
    most : int
        How many wires there is room for.

    Returns
    -------
    list of tuple of (str, str)
        Every wire when they fit, the strongest first. Otherwise the strongest one of each box, so that no box looks unused,
        and then the strongest of the others.
    """
    ranked = sorted(between, key=lambda pair: (-between[pair], pair))
    seen, needed = set(), set()
    for pair in ranked:
        if not seen.issuperset(pair):
            needed.add(pair)
            seen.update(pair)
    spare = [pair for pair in ranked if pair not in needed]
    needed.update(spare[: max(0, most - len(needed))])
    return [pair for pair in ranked if pair in needed]
