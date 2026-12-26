"""Give the boxes of the first picture their places, and keep them in ``.whorl/layout.json`` so that no box moves later."""

import json

from ..own_folder import make_own_folder

PLACE = ".whorl/layout.json"
"""Where the places are kept, from the top of the repo. The team commits it."""

GROUPS = {"service": 0, "queue": 1, "db": 1, "external": 2}
"""What stands beside each other: apps on the left, what keeps data and work beside them, and outside services on the right."""

MOST_IN_COLUMN = 6
"""How many boxes stand below each other."""

IN_ROW = 4
"""How many boxes that no wire touches stand beside each other."""

ASIDE = 4
"""How many rows away is as bad as one column away, for a new box."""


def key_of(box):
    """
    Name a box by what doesn't change when its words do.

    Parameters
    ----------
    box : dict
        The box.

    Returns
    -------
    str
        An app's folder, and ``.`` for the repo's own. For the others what the box says.
    """
    return box["repo"]["path"] if box["kind"] == "service" else box["label"]


def read_places(root):
    """
    Read the places that a repo's team keeps.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    dict of str to tuple of (int, int) or None
        The column and the row of each box, by `key_of`. None when the file can't be read, for one after a merge that left its
        marks in it. Lines that don't say a place are left out.
    """
    try:
        said = json.loads((root / PLACE).read_text(encoding="utf-8"))["system"]
        return {key: tuple(at) for key, at in said.items() if _is_place(at)}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _is_place(at):
    """
    Tell whether something is a column and a row.

    Parameters
    ----------
    at : object
        What the file has for a box.

    Returns
    -------
    bool
        Whether it is.
    """
    return isinstance(at, list) and [type(part) for part in at] == [int, int] and min(at) >= 0


def keep_places(root, graph):
    """
    Keep the places of a map's boxes.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    graph : dict
        The map.

    Returns
    -------
    bool or None
        Whether the file had to change. None when it can't be read, and then it is left for a person to mend.

    Notes
    -----
    The place of a box that has gone is kept, since it may come back with another branch, until a new box needs it.
    """
    known = read_places(root)
    if known is None:
        return None
    now = {key_of(box): (box["pos"]["x"], box["pos"]["y"]) for box in graph["nodes"] if box["id"].startswith("system#")}
    taken = set(now.values())
    places = {key: at for key, at in known.items() if at not in taken} | now
    changed = places != known
    if changed:
        make_own_folder((root / PLACE).parent)
        lines = ",\n".join(f"    {json.dumps(key, ensure_ascii=False)}: {json.dumps(at)}" for key, at in sorted(places.items()))
        (root / PLACE).write_text(f'{{\n  "system": {{\n{lines}\n  }}\n}}\n', encoding="utf-8", newline="\n")
    return changed


def place_boxes(system, known):
    """
    Give every box its place.

    Parameters
    ----------
    system : dict
        The picture, whose boxes get their ``pos``.
    known : dict of str to tuple of (int, int) or None
        The places from `read_places`.
    """
    boxes, wires = {key_of(box): box for box in system["nodes"]}, []
    names = {box["id"]: key for key, box in boxes.items()}
    for wire in system["edges"]:
        wires.append((names[wire["from"]], names[wire["to"]]))
    places, taken = {}, set()
    for key in sorted(boxes):
        if known and key in known and known[key] not in taken:  # two branches may each have put a box there
            places[key] = known[key]
            taken.add(known[key])
    if places:
        for key in boxes:
            if key not in places:
                places[key] = _free_spot(key, boxes, wires, places)
    else:
        places = _fresh(boxes, wires)
    for key, box in boxes.items():
        box["pos"] = dict(zip("xy", places[key], strict=True))


def _fresh(boxes, wires):
    """
    Place all boxes at once.

    Parameters
    ----------
    boxes : dict of str to dict
        The boxes, in the order to use.
    wires : list of tuple of (str, str)
        The wires between them.

    Returns
    -------
    dict of str to tuple of (int, int)
        The column and the row of each. Shorter columns stand in the middle of the tallest one. Boxes that no wire touches
        stand together, below the others.
    """
    joined, groups = {key for wire in wires for key in wire}, {}
    for key, box in boxes.items():
        if key in joined:
            groups.setdefault(GROUPS[box["kind"]], []).append(key)
    columns = []
    for _, group in sorted(groups.items()):
        parts = -(-len(group) // MOST_IN_COLUMN)
        columns += [group[part::parts] for part in range(parts)]
    tallest = max(map(len, columns), default=0)
    places = {key: (at, (tallest - len(column)) // 2 + row) for at, column in enumerate(columns) for row, key in enumerate(column)}
    alone = [key for key in boxes if key not in joined]
    return places | {key: (at % IN_ROW, tallest + at // IN_ROW) for at, key in enumerate(alone)}


def _free_spot(key, boxes, wires, places):
    """
    Find a place for a new box, near what it is joined to, where no other box stands.

    Parameters
    ----------
    key : str
        The box.
    boxes : dict of str to dict
        All boxes.
    wires : list of tuple of (str, str)
        The wires between them.
    places : dict of str to tuple of (int, int)
        The places that are taken.

    Returns
    -------
    tuple of (int, int)
        The column and the row: the nearest free one to the boxes of its sort, and to the row of its neighbours.
    """
    wide, tall = (1 + max(part) for part in zip(*places.values(), strict=True))
    near = [places[other] for wire in wires if key in wire for other in wire if other != key and other in places]
    group = GROUPS.get(boxes[key]["kind"])
    alike = [places[other][0] for other in places if GROUPS.get(boxes[other]["kind"]) == group and any(other in wire for wire in wires)]
    if near:
        row = sum(at[1] for at in near) / len(near)
        column = min(alike) if alike else min(group, wide)
    else:
        row, column = tall, 0
    spots = [(x, y) for x in range(wide + 1) for y in range(tall + 1) if (x, y) not in places.values()]
    return min(spots, key=lambda at: (ASIDE * abs(at[0] - column) + abs(at[1] - row), at[1], at[0]))
