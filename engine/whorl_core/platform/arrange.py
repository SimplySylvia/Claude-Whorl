"""Give the boxes of a platform their places: what comes in on the left, what is kept on the right, and each network in a frame."""

from .sorts import RUNS, STORES, WORK

MOST_IN_COLUMN = 6
"""How many boxes stand below each other."""

DEEPEST = 2
"""How many columns further right a program can stand than the first that asks it."""

SWEEPS = 4
"""How many times the rows are put in the order of what they are joined to."""

FIRST = ("way in", "site", "schedule")
"""Sorts that stand on the left."""

FRAMES = {"public": "Public subnets", "app": "Private · app", "data": "Private · data"}
"""The zones that get a frame, and its title."""

ZONES = ("in", "public", "runs", "app", "data", "rest", "started")
"""The zones, from the left. No two share a column, so a frame never holds a box that isn't in its network."""


def zone_of(sort, network):
    """
    Tell in which zone a box stands.

    Parameters
    ----------
    sort : str
        What it is, in the words of `sorts`.
    network : str
        The part of the network it is in: ``public``, ``private`` or empty.

    Returns
    -------
    str
        One of `ZONES`.
    """
    if network == "public":
        return "public"
    if network == "private":
        return "data" if sort in STORES else "app"
    return "in" if sort in FIRST else "runs" if sort in RUNS else "rest"


def put_started_last(zones, sorts, wires):
    """
    Move what only a workflow, a queue or a schedule starts to the right of it.

    Parameters
    ----------
    zones : dict of str to str
        The zone of each box, which is changed.
    sorts : dict of str to str
        What each box is.
    wires : iterable of tuple of (str, str)
        The wires between them.
    """
    before = {}
    for start, end in wires:
        before.setdefault(end, []).append(start)
    asking = {start for start, _ in wires}
    for box, starts in before.items():
        if zones[box] == "runs" and box not in asking and all(sorts[start] in WORK and zones[start] == "rest" for start in starts):
            zones[box] = "started"


def arrange(zones, wires):
    """
    Give every box a column and a row.

    Parameters
    ----------
    zones : dict of str to str
        The zone of each box, in the order to use where nothing else decides.
    wires : list of tuple of (str, str)
        The wires between them.

    Returns
    -------
    dict of str to tuple of (int, int)
        The column and the row of each. Shorter columns stand in the middle of the tallest one.
    """
    columns = []
    for zone in ZONES:
        own = [box for box, at in zones.items() if at == zone]
        depth = _depths(own, wires) if zone in ("runs", "app") else dict.fromkeys(own, 0)
        for level in range(DEEPEST + 1):
            group = [box for box in own if depth[box] == level]
            parts = -(-len(group) // MOST_IN_COLUMN)
            columns += [group[part::parts] for part in range(parts)]
    _untangle(columns, wires)
    tallest = max(map(len, columns), default=0)
    return {box: (at, (tallest - len(column)) // 2 + row) for at, column in enumerate(columns) for row, box in enumerate(column)}


def _depths(boxes, wires):
    """
    Tell how many programs stand before each one.

    Parameters
    ----------
    boxes : list of str
        The programs.
    wires : list of tuple of (str, str)
        All wires.

    Returns
    -------
    dict of str to int
        0 for one that no other asks, at most `DEEPEST`. A wire that closes a circle doesn't count.
    """
    leads = {box: [end for start, end in wires if start == box and end in boxes and end != box] for box in boxes}
    asked = {end for ends in leads.values() for end in ends}
    depth = dict.fromkeys(boxes, 0)

    def walk(box, way):
        """
        Follow the wires from a program.

        Parameters
        ----------
        box : str
            The program.
        way : tuple of str
            Those before it.
        """
        for end in leads[box]:
            if end not in way and depth[end] < min(DEEPEST, len(way)):
                depth[end] = min(DEEPEST, len(way))
                walk(end, (*way, end))

    for box in boxes:
        if box not in asked:
            walk(box, (box,))
    return depth


def _untangle(columns, wires):
    """
    Put the boxes of each column in the order of what they are joined to, so that fewer wires cross.

    Parameters
    ----------
    columns : list of list of str
        The boxes of each column, which are put in order.
    wires : list of tuple of (str, str)
        The wires.
    """
    joined = {}
    for start, end in wires:
        joined.setdefault(start, []).append(end)
        joined.setdefault(end, []).append(start)
    for sweep in range(SWEEPS):
        for column in columns if sweep % 2 == 0 else reversed(columns):
            row = {box: at - len(each) / 2 for each in columns for at, box in enumerate(each)}
            near = {box: [row[other] for other in joined.get(box, ()) if other not in column] for box in column}
            column.sort(key=lambda box: sum(near[box]) / len(near[box]) if near[box] else row[box])


def frames(zones):
    """
    Make the frames around the parts of the network.

    Parameters
    ----------
    zones : dict of str to str
        The zone of each box, by its id.

    Returns
    -------
    list of dict
        The ``regions`` of the picture.
    """
    found = []
    for zone, title in FRAMES.items():
        inside = [box for box, at in zones.items() if at == zone]
        if inside:
            found.append({"id": zone, "title": title, "nodes": inside, "tint": "slate", "source": "the names of its subnets"})
    return found
