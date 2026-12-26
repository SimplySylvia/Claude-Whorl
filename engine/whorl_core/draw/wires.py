"""Find the way of each wire between the boxes, in straight lines with few corners."""

import heapq
from typing import NamedTuple

CORNER = 40
"""How many pixels of way a corner is worth."""

BESIDE = 260
"""What it costs to run along another wire for one stretch, when they don't belong together."""

ACROSS = 25
"""What it costs to cross one."""

LANES = 3
"""How many wires fit side by side between two boxes."""

SIDES = {"right": (1, 0), "down": (0, 1), "left": (-1, 0), "up": (0, -1)}
"""The ways to go."""


class Box(NamedTuple):
    """
    Where a box stands.

    Attributes
    ----------
    x, y : float
        The corner at the top left, in pixels.
    w, h : float
        Its size.
    """

    x: float
    y: float
    w: float
    h: float

    def port(self, side):
        """
        Find the middle of a side.

        Parameters
        ----------
        side : str
            One of `SIDES`.

        Returns
        -------
        tuple of (float, float)
            The point.
        """
        dx, dy = SIDES[side]
        return self.x + self.w * (1 + dx) / 2, self.y + self.h * (1 + dy) / 2


def route(boxes, wires, columns, rows, ahead):
    """
    Lay all wires of one half.

    Parameters
    ----------
    boxes : dict of str to Box
        The boxes that are there, by name.
    wires : list of tuple of (str, str, str)
        The boxes that each wire joins, and what it says. The first ones get the best ways.
    columns, rows : list of tuple of (float, float)
        Where each column and row starts and ends, also those with no box in this half. The first and the last are the margins.
    ahead : str
        The side of a box that wires like to leave from: ``right`` or ``down``.

    Returns
    -------
    list of list of tuple of (float, float)
        The corners of each wire, from its start to its end.
    """
    xs, ys = _lines(columns), _lines(rows)
    shut = {(x, y) for x in xs for y in ys for box in boxes.values() if box.x <= x <= box.x + box.w and box.y <= y <= box.y + box.h}
    used, found = {}, []
    for wire in wires:
        start, end, _ = wire
        way = _way(boxes[start], boxes[end], (xs, ys), shut, used, wire, ahead) or [
            boxes[start].port("down"),
            boxes[end].port("up"),
        ]
        for one, other in zip(way, way[1:], strict=False):
            used.setdefault(frozenset((one, other)), wire)
            used.setdefault(one, wire)
        found.append(_corners(way))
    return found


def _lines(spans):
    """
    List where a wire may run.

    Parameters
    ----------
    spans : list of tuple of (float, float)
        The columns or the rows, with a margin of no width at both ends.

    Returns
    -------
    list of float
        The edges and the middle of each, and some lanes in each space between two.
    """
    at = {edge for start, end in spans[1:-1] for edge in (start, (start + end) / 2, end)}
    for (_, end), (start, _) in zip(spans, spans[1:], strict=False):
        at |= {end + (start - end) * lane / (LANES + 1) for lane in range(1, LANES + 1)}
    return sorted(at)


def _together(one, other):
    """
    Tell whether two wires may share a stretch.

    Parameters
    ----------
    one, other : tuple of (str, str, str)
        The wires.

    Returns
    -------
    bool
        Whether they lead to the same box, or leave the same one and say nothing. Two that say ``yes`` and ``no`` stay apart.
    """
    return one[1] == other[1] or one[0] == other[0] and not one[2] and not other[2]


def _way(start, end, lines, shut, used, wire, ahead):
    """
    Find the cheapest way for one wire.

    Parameters
    ----------
    start, end : Box
        The boxes it joins.
    lines : tuple of (list of float, list of float)
        Where it may run, across and down.
    shut : set of tuple of (float, float)
        The points that boxes cover.
    used : dict
        The points and stretches that have a wire, with the first of those.
    wire : tuple of (str, str, str)
        This one.
    ahead : str
        As `route` takes it.

    Returns
    -------
    list of tuple of (float, float) or None
        Every point on the way. None when there is none.
    """
    xs, ys = lines
    column, row = {x: at for at, x in enumerate(xs)}, {y: at for at, y in enumerate(ys)}
    ends = {end.port(side): _opposite(side) for side in SIDES}
    waiting = [(0 if side == ahead else CORNER if side != "up" else 3 * CORNER, start.port(side), side, None) for side in SIDES]
    heapq.heapify(waiting)
    came = {}
    while waiting:
        cost, at, side, before = heapq.heappop(waiting)
        if (at, side) in came:
            continue
        came[at, side] = before
        if ends.get(at) == side:
            return _back(came, (at, side))
        for turn, (dx, dy) in SIDES.items():
            if turn == _opposite(side) or (before is None and turn != side):
                continue
            to = column[at[0]] + dx, row[at[1]] + dy
            if not (0 <= to[0] < len(xs) and 0 <= to[1] < len(ys)):
                continue
            there = xs[to[0]], ys[to[1]]
            if there in shut and ends.get(there) != turn:
                continue
            more = abs(there[0] - at[0]) + abs(there[1] - at[1]) + (CORNER if turn != side else 0)
            more += CORNER if ends.get(there) == turn and turn != ahead else 0
            if not _together(used.get(frozenset((at, there)), wire), wire):
                more += BESIDE
            elif not _together(used.get(there, wire), wire):
                more += ACROSS
            heapq.heappush(waiting, (cost + more, there, turn, (at, side)))
    return None


def _opposite(side):
    """
    Turn around.

    Parameters
    ----------
    side : str
        One of `SIDES`.

    Returns
    -------
    str
        The other way.
    """
    return {"right": "left", "left": "right", "up": "down", "down": "up"}[side]


def _back(came, last):
    """
    Walk back over a way that was found.

    Parameters
    ----------
    came : dict
        Where each point was reached from.
    last : tuple
        The last point and the way it was reached.

    Returns
    -------
    list of tuple of (float, float)
        The points, from the start.
    """
    way = []
    while last:
        way.append(last[0])
        last = came[last]
    return way[::-1]


def _corners(way):
    """
    Leave out the points on a straight line.

    Parameters
    ----------
    way : list of tuple of (float, float)
        The points.

    Returns
    -------
    list of tuple of (float, float)
        The first, the last and the corners.
    """
    middle = [b for a, b, c in zip(way, way[1:], way[2:], strict=False) if not (a[0] == b[0] == c[0] or a[1] == b[1] == c[1])]
    return [way[0], *middle, way[-1]]
