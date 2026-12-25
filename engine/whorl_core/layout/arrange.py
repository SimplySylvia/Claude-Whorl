"""Give the boxes of a folder's or a file's picture their places, so that calls run from left to right."""

MOST_COLUMNS = 5
"""How far to the right calls are followed. What is called from further on stands in the last column."""

MOST_IN_COLUMN = 8
"""How tall a column may get before it is split in two. More can't be read when all of it is on the screen."""


def arrange(keys, wires):
    """
    Place boxes by what calls what.

    Parameters
    ----------
    keys : list of str
        The boxes, in the order to use where the calls leave a choice.
    wires : list of tuple of (str, str)
        The calls between them, from and to, the strongest first.

    Returns
    -------
    dict of str to tuple of (int, int)
        The column and the row of each. Boxes that no wire touches stand together, below the others.
    """
    joined = {key for wire in wires for key in wire}
    depths = _depths([key for key in keys if key in joined], wires)
    columns = [[] for _ in range(MOST_COLUMNS)]
    for key, depth in depths.items():
        columns[min(depth, MOST_COLUMNS - 1)].append(key)
    places = _stacked([part for column in columns for part in _split(column)], wires, keys)
    below = 1 + max((row for _, row in places.values()), default=-1)
    alone = [key for key in keys if key not in joined]
    wide = max(1 + max((column for column, _ in places.values()), default=0), 4 if len(alone) < 17 else 6)
    for at, key in enumerate(alone):
        places[key] = (at % wide, below + at // wide)
    return places


def _depths(keys, wires):
    """
    Count how many calls in a row lead to each box.

    Parameters
    ----------
    keys : list of str
        The boxes.
    wires : list of tuple of (str, str)
        The calls between them, the strongest first.

    Returns
    -------
    dict of str to int
        The length of the longest way there. Where calls go round in a circle, the weakest one runs from right to left and
        doesn't count.
    """
    calls = {key: [] for key in keys}
    for start, end in wires:
        if not _leads_to(end, start, calls):
            calls[start].append(end)
    depths, waiting = dict.fromkeys(keys, 0), [*keys]
    while waiting:
        key = waiting.pop()
        for end in calls[key]:
            if depths[end] <= depths[key]:
                depths[end] = depths[key] + 1
                waiting.append(end)
    return depths


def _leads_to(start, end, calls):
    """
    Tell whether calls lead from one box to another.

    Parameters
    ----------
    start, end : str
        The two boxes.
    calls : dict of str to list of str
        What each one calls.

    Returns
    -------
    bool
        Whether they do. A box leads to itself.
    """
    seen, waiting = {start}, [start]
    while waiting:
        key = waiting.pop()
        if key == end:
            return True
        waiting += [other for other in calls[key] if other not in seen]
        seen.update(calls[key])
    return False


def _split(column):
    """
    Split a column that is too tall.

    Parameters
    ----------
    column : list of str
        The boxes in it.

    Returns
    -------
    list of list of str
        Columns of about the same height, or none when there is no box.
    """
    parts = -(-len(column) // MOST_IN_COLUMN)
    return [column[at::parts] for at in range(parts)]


def _stacked(columns, wires, keys):
    """
    Order the boxes in each column, so that a box stands near what calls it.

    Parameters
    ----------
    columns : list of list of str
        The boxes, by column.
    wires : list of tuple of (str, str)
        The calls between them.
    keys : list of str
        The boxes in the order to use when nothing else decides.

    Returns
    -------
    dict of str to tuple of (int, int)
        The column and the row of each.
    """
    first = {key: at for at, key in enumerate(keys)}
    callers = {}
    for start, end in wires:
        callers.setdefault(end, []).append(start)
    places, tallest = {}, max(map(len, columns), default=0)
    for x, column in enumerate(columns):
        near = {}
        for key in column:
            rows = [places[caller][1] for caller in callers.get(key, ()) if caller in places]
            near[key] = sum(rows) / len(rows) if rows else tallest / 2
        top = (tallest - len(column)) // 2
        for y, key in enumerate(sorted(column, key=lambda key: (near[key], first[key]))):
            places[key] = (x, top + y)
    return places
