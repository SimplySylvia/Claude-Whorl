"""Give the boxes of both halves one place each, so that what stayed stands where it stood."""

import re
from difflib import SequenceMatcher

MOST = 12
"""How many boxes a picture has. A bigger change is cut to the part that moved."""


def cut_down(both):
    """
    Keep what changed, with one step either side.

    Parameters
    ----------
    both : changed.Both
        The picture before and after.

    Returns
    -------
    list of str
        The names of the steps to draw, in their order. All of them when there are no more than `MOST`.
    """
    if len(both.steps) <= MOST:
        return list(both.steps)
    moved = [name for name, step in both.steps.items() if step.how != "same"]
    moved.sort(key=lambda name: _refuses(both.steps[name]))
    moved += [end for wire, how in both.wires.items() if how != "same" for end in wire[:2]]
    beside = [end for start, stop, _ in both.wires for end in (start, stop) if start in moved or stop in moved]
    first = [next(iter(both.steps))] if both.kind != "system" else []
    kept = list(dict.fromkeys([*first, *moved, *beside]))[:MOST]
    return [name for name in both.steps if name in kept]


def _refuses(step):
    """
    Tell whether a step only answers that something is wrong. Those are the first to leave out.

    Parameters
    ----------
    step : changed.Step
        The step.

    Returns
    -------
    bool
        Whether it is a reply with an error's number.
    """
    return bool(re.fullmatch(r"Reply [45]\d\d", (step.after or step.before)["label"]))


def places(both, names):
    """
    Give each step a column and a row.

    Parameters
    ----------
    both : changed.Both
        The picture before and after.
    names : list of str
        The steps to draw.

    Returns
    -------
    dict of str to tuple of (int, int)
        The column and the row, by the step's name. One that is gone may have the place of one that is new, since they are never in
        the same half.
    """
    after = {name: both.steps[name].after["pos"] for name in names if both.steps[name].after}
    gone = {name: both.steps[name].before["pos"] for name in names if not both.steps[name].after}
    stayed = {name: both.steps[name].before["pos"] for name in names if both.steps[name].before and both.steps[name].after}
    of_new, of_old = _slots(_rows(after), _rows({**stayed, **gone}), set(stayed))
    at = {name: (pos["x"], of_new[pos["y"]]) for name, pos in after.items()}
    taken = {at[name] for name in stayed}
    for name, pos in gone.items():
        column = pos["x"]
        while (column, of_old[pos["y"]]) in taken:
            column += 1
        at[name] = column, of_old[pos["y"]]
        taken.add(at[name])
    if both.kind == "function":  # what it calls hangs below it, so the wires don't run up and down
        at[next(iter(at))] = min(column for column, _ in at.values()), min(row for _, row in at.values())
    columns, rows = (sorted({place[axis] for place in at.values()}) for axis in (0, 1))
    return {name: (columns.index(at[name][0]), rows.index(at[name][1])) for name in names}


def _rows(at):
    """
    Put boxes together by row.

    Parameters
    ----------
    at : dict of str to dict
        The place of each box in its own picture.

    Returns
    -------
    dict of int to list of str
        The boxes of each row, from the top, each row from left to right.
    """
    rows = {}
    for name in sorted(at, key=lambda name: (at[name]["y"], at[name]["x"], name)):
        rows.setdefault(at[name]["y"], []).append(name)
    return rows


def _slots(new, old, stayed):
    """
    Line up the rows of two pictures.

    Parameters
    ----------
    new, old : dict of int to list of str
        The rows, from `_rows`.
    stayed : set of str
        The boxes that are in both.

    Returns
    -------
    tuple of (dict of int to int, dict of int to int)
        The shared row,
        by the row in the newer picture and by that in the older one. A row in only one of them gets a row of its own,
        beside one that is only in the other.
    """
    shared = [
        {y: next((name for name in reversed(row) if name in stayed), (at, y)) for y, row in rows.items()}
        for at, rows in enumerate((new, old))
    ]
    (ys, names), (old_ys, old_names) = ((list(rows), list(rows.values())) for rows in shared)
    of_new, of_old, slot = {}, {}, 0
    for _, a, b, c, d in SequenceMatcher(None, names, old_names, autojunk=False).get_opcodes():
        of_new |= {y: slot + at for at, y in enumerate(ys[a:b])}
        of_old |= {y: slot + at for at, y in enumerate(old_ys[c:d])}
        slot += max(b - a, d - c)
    return of_new, of_old
