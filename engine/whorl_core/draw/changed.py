"""Pair the boxes of a picture before and after a change, and say what became of each."""

import re
from difflib import SequenceMatcher
from typing import NamedTuple

from ..entries.find import TESTS
from .words import findings_in

ALIKE = 0.6
"""How much two labels must look like each other, from 0 to 1, to be the same step with a change in it."""

DRAWN = ("function", "loop")
"""The kinds of pictures that this compares."""

LINE = re.compile(r"[^·]*\bL\d+(–\d+)?|:\d+")
"""The part of a box's second line that says where it is, and that changes when code moves."""

FROM_OUTSIDE = "enter"
"""The box of a loop that only says where the way in is. It never changes, so a picture for a pull request leaves it out."""


class Step(NamedTuple):
    """
    A box, before and after.

    Attributes
    ----------
    before, after : dict or None
        The box in each picture. None where it isn't there.
    how : str
        ``same``, ``changed``, ``new`` or ``gone``.
    """

    before: dict
    after: dict
    how: str


class Both(NamedTuple):
    """
    A picture before and after a change.

    Attributes
    ----------
    before, after : dict or None
        The two pictures, as `page.parts.pictures_of` gives them. None where there is none.
    steps : dict of str to Step
        The boxes, by a name that both halves share. Those of the newer picture come first.
    wires : dict of tuple of (str, str, str) to str
        ``same``, ``new`` or ``gone``, by the two steps a wire joins and what it says.
    """

    before: dict
    after: dict
    steps: dict
    wires: dict

    @property
    def changes(self):
        """
        Count what isn't the same.

        Returns
        -------
        int
            How many steps and wires.
        """
        return sum(step.how != "same" for step in self.steps.values()) + sum(how != "same" for how in self.wires.values())


def pair(maps, id):
    """
    Compare a picture with what it was.

    Parameters
    ----------
    maps : maps.Maps
        The two maps.
    id : str
        The picture's id in the newer map.

    Returns
    -------
    Both
        The two pictures and what differs. ``before`` is None when it is new.
    """
    after = maps.after.pictures[id]
    before = maps.before.pictures.get(maps.moved.get(id, id)) or _loop_before(maps, after)
    old, new = _boxes(before), _boxes(after)
    names = _in_order(old, new)
    names |= _alike(
        {name: box for name, box in old.items() if name not in names.values()},
        {name: box for name, box in new.items() if name not in names},
    )
    steps = {}
    for name, box in new.items():
        if name not in names:
            steps[name] = Step(None, box, "new")
        else:
            was = old[names[name]]
            same = _looks(maps.before, before, was) == _looks(maps.after, after, box)
            steps[name] = Step(was, box, "same" if same else "changed")
    steps = {name: steps[name] for name in new}
    kept = {was: name for name, was in names.items()}
    for name, box in old.items():
        if name not in kept:
            kept[name] = name if name not in steps else f"{name} before"
            steps[kept[name]] = Step(box, None, "gone")
    was, now = _wires(before, kept), _wires(after, {name: name for name in new})
    wires = {wire: "same" if wire in was else "new" for wire in now} | {wire: "gone" for wire in was if wire not in now}
    return Both(before, after, steps, wires)


def changed_pictures(maps):
    """
    Find the functions and loops that look different after a change.

    Parameters
    ----------
    maps : maps.Maps
        The two maps.

    Returns
    -------
    list of tuple of (str, Both)
        Each picture's id and what differs: first those where Whorl finds something else than before, then by how much changes.
        Those that are new aren't in it, and neither are those of tests.
    """
    found = []
    for id, picture in maps.after.pictures.items():
        if (
            picture["graph"]["kind"] in DRAWN
            and picture != maps.before.pictures.get(id)
            and not TESTS.search(picture["graph"]["file"])
        ):
            both = pair(maps, id)
            if both.before and both.changes:
                same = findings_in(maps.before, both.before) == findings_in(maps.after, both.after)
                found.append((same, -both.changes, picture["graph"]["file"], picture["graph"]["start_line"], id, both))
    return [(id, both) for *_, id, both in sorted(found, key=lambda one: one[:5])]


def _loop_before(maps, picture):
    """
    Find what a loop was when its first line changed, which gives it another id.

    Parameters
    ----------
    maps : maps.Maps
        The two maps.
    picture : dict
        The loop's picture in the newer map.

    Returns
    -------
    dict or None
        Its picture in the older map: the loop of the same function that stands in the same place among those with no counterpart.
        None for a new loop, and for a function.
    """
    owner = picture["graph"].get("code_of")
    if picture["graph"]["kind"] != "loop" or not owner:
        return None
    old = _loops_of(maps.before, maps.moved.get(owner, owner))
    new = _loops_of(maps.after, owner)
    taken = {maps.moved.get(id, id) for id in new}
    left_old, left_new = [id for id in old if id not in taken], [id for id in new if maps.moved.get(id, id) not in old]
    at = left_new.index(picture["graph"]["id"]) if picture["graph"]["id"] in left_new else len(left_old)
    return maps.before.pictures[left_old[at]] if at < len(left_old) else None


def _loops_of(taken, owner):
    """
    List the loops of a function.

    Parameters
    ----------
    taken : history.changes.Taken
        A map.
    owner : str
        The id of the function's picture.

    Returns
    -------
    list of str
        Their ids, in the order of the code.
    """
    loops = [
        one["graph"] for one in taken.pictures.values() if one["graph"]["kind"] == "loop" and one["graph"].get("code_of") == owner
    ]
    return [graph["id"] for graph in sorted(loops, key=lambda graph: (graph["start_line"], graph["id"]))]


def _boxes(picture):
    """
    List the boxes that are drawn.

    Parameters
    ----------
    picture : dict or None
        A picture.

    Returns
    -------
    dict of str to dict
        By the box's id within the picture.
    """
    boxes = {box["id"].partition("#")[2]: box for box in picture["nodes"]} if picture else {}
    return {name: box for name, box in boxes.items() if name != FROM_OUTSIDE}


def _in_order(old, new):
    """
    Pair the boxes with the same words, in the order of the code.

    Parameters
    ----------
    old, new : dict of str to dict
        The boxes of both pictures.

    Returns
    -------
    dict of str to str
        The name of the older box, by that of the newer. The order matters when a loop asks the same thing twice.
    """
    rows = [sorted(boxes, key=lambda name: (boxes[name].get("lines") or [0], name)) for boxes in (old, new)]
    words = [[(boxes[name]["kind"], boxes[name]["label"]) for name in row] for boxes, row in zip((old, new), rows, strict=True)]
    found = {}
    for was, now, many in SequenceMatcher(None, *words, autojunk=False).get_matching_blocks():
        found |= dict(zip(rows[1][now : now + many], rows[0][was : was + many], strict=True))
    left = {name for name in old if name not in found.values()}
    return found | {name: name for name in new if name not in found and name in left}


def _alike(old, new):
    """
    Pair the boxes whose words changed a little.

    Parameters
    ----------
    old, new : dict of str to dict
        The boxes of both pictures that have no counterpart yet.

    Returns
    -------
    dict of str to str
        The name of the older box, by that of the newer. Those that look most like each other go first. When one loop
        is left on each side, it is the same one with another head.
    """
    scores = sorted(
        (-SequenceMatcher(None, old[was]["label"], new[now]["label"], autojunk=False).ratio(), at, to, was, now)
        for at, was in enumerate(old)
        for to, now in enumerate(new)
        if old[was]["kind"] == new[now]["kind"] and ("exit" in old[was].get("tags", ())) == ("exit" in new[now].get("tags", ()))
    )
    found = {}
    for score, _, _, was, now in scores:
        if -score >= ALIKE and now not in found and was not in found.values():
            found[now] = was
    done = {*found.values()}, {*found}
    heads = [
        [name for name in boxes if name not in known and boxes[name]["kind"] == "loop-head"]
        for boxes, known in zip((old, new), done, strict=True)
    ]
    if len(heads[0]) == len(heads[1]) == 1:
        found[heads[1][0]] = heads[0][0]
    return found


def _looks(taken, picture, box):
    """
    Take what matters of a box.

    Parameters
    ----------
    taken : history.changes.Taken
        The map it is on.
    picture : dict
        Its picture.
    box : dict
        The box.

    Returns
    -------
    tuple
        Its words, and in a loop its code without the spaces around each line. A way out has no code of its own. Code that only
        moved to other lines looks the same.
    """
    if picture["graph"]["kind"] == "function":  # there a box is a call, and what is done with its answer isn't drawn
        return box["label"], LINE.sub("", box.get("sub", ""))
    lines = taken.files.get(picture["graph"]["file"], [])
    code = () if "exit" in box.get("tags", ()) else [lines[at - 1].strip() for at in box.get("lines", ()) if at <= len(lines)]
    return box["label"], tuple(code)


def _wires(picture, names):
    """
    List the wires between the boxes that are drawn.

    Parameters
    ----------
    picture : dict or None
        A picture.
    names : dict of str to str
        The name of each step, by its box.

    Returns
    -------
    list of tuple of (str, str, str)
        The steps it joins, and what it says.
    """
    ends = (
        [(*(wire[end].partition("#")[2] for end in ("from", "to")), wire.get("label", "")) for wire in picture["edges"]]
        if picture
        else []
    )
    return [(names[start], names[end], says) for start, end, says in ends if start in names and end in names]
