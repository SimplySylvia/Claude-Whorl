"""Pair the boxes of a picture before and after a change, and say what became of each."""

import re
from difflib import SequenceMatcher
from typing import NamedTuple

from ..entries.find import TESTS
from ..platform.draw import LISTED
from .words import findings_in

ALIKE = 0.6
"""How much two labels must look like each other, from 0 to 1, to be the same step with a change in it."""

DRAWN = ("function", "loop", "flow", "states", "system", "platform")
"""The kinds of pictures that this compares."""

WHOLE = ("flow", "states", "system", "platform")
"""Those that need no half for before when something only came: a path, the states of something, who talks to whom, what runs where."""

FEW = 3
"""How many settings of a part are told when it changes."""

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

    @property
    def kind(self):
        """
        Tell what sort of picture it is.

        Returns
        -------
        str
            One of `DRAWN`.
        """
        return self.after["graph"]["kind"]

    @property
    def place(self):
        """
        Find the code that it shows.

        Returns
        -------
        tuple of (str, int)
            The file and the line. Empty and 0 for the system and the platform, which have no code of their own.
        """
        graph = self.after["graph"]
        file, _, line = (
            graph["seed"].rpartition(":") if "seed" in graph else (graph.get("file", ""), "", graph.get("start_line", 0))
        )
        return file, int(line)

    @property
    def sides(self):
        """
        Say which halves are worth drawing.

        Returns
        -------
        tuple of str
            ``before`` and ``after``. Only the last when there was nothing before, and for one of `WHOLE` where nothing goes away
            or changes.
        """
        ways = {step.how for step in self.steps.values()}
        ways |= set(self.wires.values()) if self.kind != "flow" else set()  # a step put into a path always cuts a wire
        alone = not self.before or self.kind in WHOLE and ways <= {"same", "new"}
        return ("after",) if alone else ("before", "after")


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
    before = maps.before.pictures.get(maps.moved.get(id, id)) or _loop_before(maps, after) or _states_before(maps, after)
    old, new = _boxes(before), _boxes(after)
    now = _new_names(maps)
    known = {name: {**box, "label": now(box["label"])} for name, box in old.items()}  # another name for the same is no change
    names = _in_order(known, new)
    names |= _alike(
        {name: box for name, box in known.items() if name not in names.values()},
        {name: box for name, box in new.items() if name not in names},
    )
    steps = {}
    for name, box in new.items():
        if name not in names:
            steps[name] = Step(None, box, "new")
        else:
            was = old[names[name]]
            same = _looks(maps.before, before, known[names[name]], now) == _looks(maps.after, after, box)
            steps[name] = Step(was, box, "same" if same else "changed")
    steps = {name: steps[name] for name in new}
    if after["graph"]["kind"] == "platform":
        steps = {name: _told(step, maps.lost) for name, step in steps.items()}
    kept = {was: name for name, was in names.items()}
    for name, box in old.items():
        if name not in kept:
            kept[name] = name if name not in steps else f"{name} before"
            step = Step(box, None, "gone")
            steps[kept[name]] = _told(step, maps.lost) if after["graph"]["kind"] == "platform" else step
    was, now = _wires(before, kept), _wires(after, {name: name for name in new})
    wires = {wire: "same" if wire in was else "new" for wire in now} | {wire: "gone" for wire in was if wire not in now}
    return Both(before, after, steps, wires)


def changed_pictures(maps):
    """
    Find the pictures that look different after a change.

    Parameters
    ----------
    maps : maps.Maps
        The two maps.

    Returns
    -------
    list of tuple of (str, Both)
        Each picture's id and what differs: first those where Whorl finds something else than before, then by how much changes.
        A new function or loop isn't in it, but a new path is. Tests aren't.
    """
    found = []
    for id, picture in maps.after.pictures.items():
        if picture["graph"]["kind"] in DRAWN and id != LISTED and picture != maps.before.pictures.get(id):
            both = pair(maps, id)
            if both.changes and (both.before or both.kind in WHOLE) and not TESTS.search(both.place[0]):
                same = findings_in(maps.before, both.before) == findings_in(maps.after, both.after)
                found.append((same, -both.changes, *both.place, id, both))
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


def _states_before(maps, picture):
    """
    Find what a state machine was when its id changed, since that holds the first file that sets the state.

    Parameters
    ----------
    maps : maps.Maps
        The two maps.
    picture : dict
        The machine's picture in the newer map.

    Returns
    -------
    dict or None
        The one with the same name in the older map, when there is just one in each that has no counterpart. None for anything else.
    """
    if picture["graph"]["kind"] != "states":
        return None
    old, new = (
        [
            one
            for id, one in mine.pictures.items()
            if one["graph"]["kind"] == "states" and one["graph"]["title"] == picture["graph"]["title"] and id not in other.pictures
        ]
        for mine, other in ((maps.before, maps.after), (maps.after, maps.before))
    )
    return old[0] if len(old) == len(new) == 1 else None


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
    if picture and picture["graph"]["kind"] == "flow":  # the box has a shorter form of a long path
        first = next(name for name, box in boxes.items() if "entry" in box.get("tags", ()))
        boxes[first] = {**boxes[first], "label": picture["graph"]["title"]}
    if picture and picture["graph"]["kind"] == "system":  # the way to all files talks to nobody
        boxes = {name: box for name, box in boxes.items() if box["kind"] != "folder"}
    return {name: box for name, box in boxes.items() if name != FROM_OUTSIDE}


def _new_names(maps):
    """
    Make what gives functions the names they have now.

    Parameters
    ----------
    maps : maps.Maps
        The two maps.

    Returns
    -------
    collections.abc.Callable
        Takes text from the older map and gives it with the newer names.
    """
    titles = [
        [taken.pictures[id]["graph"]["title"] for taken, id in ((maps.before, was), (maps.after, id))]
        for id, was in maps.moved.items()
    ]
    names = {
        old[:-2].split(".")[-1]: new[:-2].split(".")[-1]
        for old, new in titles
        if old != new and old.endswith("()") and new.endswith("()")
    }
    if not names:
        return str
    word = re.compile(rf"\b({'|'.join(map(re.escape, sorted(names)))})\b")
    return lambda text: word.sub(lambda found: names[found[1]], text)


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


def _looks(taken, picture, box, now=str):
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
    now : collections.abc.Callable, optional
        Gives the code the names of the newer map, from `_new_names`.

    Returns
    -------
    tuple
        Its words, and in a loop its code without the spaces around each line. A way out has no code of its own. Code that only
        moved to other lines looks the same.
    """
    if picture["graph"]["kind"] in ("states", "system"):  # their second line follows from the wires, or counts routes and jobs
        return (box["label"],)
    if picture["graph"]["kind"] == "platform":
        return box["label"], _facts(box)
    if picture["graph"]["kind"] != "loop":  # there a box is a call, and what is done with its answer isn't drawn
        return box["label"], LINE.sub("", box.get("sub", ""))
    lines = taken.files.get(picture["graph"]["file"], [])
    code = () if "exit" in box.get("tags", ()) else [now(lines[at - 1].strip()) for at in box.get("lines", ()) if at <= len(lines)]
    return box["label"], tuple(code)


def _facts(box):
    """
    List what is told about a part of the platform.

    Parameters
    ----------
    box : dict
        Its box.

    Returns
    -------
    dict of str to str
        What each fact says, by its name. An image counts without its version. For a box that stands for several, their names.
    """
    about = box.get("resource", {})
    found = {"": box.get("sub", "")} | {fact["about"]: fact["says"] for fact in about.get("says", ())}
    if "copies" in about:
        found["Copies"] = str(about["copies"])
    for program in about.get("programs", ()):
        found["Image"] = re.sub(r"(@|:(?!.*/)).*", "", program.get("image", ""))
        found |= {f"reads {name}": "" for name in program.get("settings", ())}
    return found | {one["name"]: "" for one in about.get("all", ())}


def _told(step, lost):
    """
    Write on a part of the platform which of its settings change, and whether it would be lost.

    Parameters
    ----------
    step : Step
        The part.
    lost : list of platform.lost.Lost
        What would be deleted or replaced.

    Returns
    -------
    Step
        The same, with other second lines when it changed, and with ``fate`` in its boxes when it would be lost.
    """
    address = (step.before or {}).get("resource", {}).get("address")
    fate = next((f"would be {one.how}" for one in lost if one.part.address == address), "")
    how = "changed" if fate and step.how == "same" else step.how
    boxes = [step.before, step.after]
    if how == "changed":
        facts = [_facts(box) for box in boxes]
        for at, (own, other) in enumerate((facts, facts[::-1])):
            differ = [f"{about} {says}".strip() for about, says in own.items() if about and other.get(about) != says]
            more = [f"{len(differ) - FEW} more"] if len(differ) > FEW else []
            boxes[at] = {**boxes[at], "sub": " · ".join([boxes[at].get("sub", ""), *differ[:FEW], *more])}
    if fate:
        boxes = [box and {**box, "fate": word} for box, word in zip(boxes, (fate, "new and empty"), strict=True)]
    return Step(*boxes, how)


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
