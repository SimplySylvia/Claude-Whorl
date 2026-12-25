"""Draw a function: what it calls and the loops in it, in the order they are written."""

from .contents import LOOP, SMALL, Item, contents, module_of
from .words import Ids, function_label, lines_label

MOST_BOXES = 40
"""About as many as a person can take in at once (PRD.md)."""

MOST_ROWS = 20
"""How tall a picture may get. More than this can't be read when all of it is on the screen."""

TRIES = ((12, 5), (9, 4), (6, 4), (4, 3), (3, 2))
"""How many boxes one box may lead to, and how many columns may follow the first. The first pair that fits is used."""


def draw_function(db, node):
    """
    Draw a function.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        The function's id.

    Returns
    -------
    dict
        ``graph``, ``nodes`` and ``edges``, as graph.json holds them.
    """
    file, name, first, last = db.execute("SELECT file, name, first_line, last_line FROM nodes WHERE id = ?", (node,)).fetchone()
    found = contents(db, node)
    shown = _merged(_worth_a_box(found))
    for most, depth in TRIES:
        items = _fitted(shown, most, depth)
        if _count(items) < MOST_BOXES and _rows(items) <= MOST_ROWS:
            break
    label, left_out = function_label(file, name), _count(found) - _count(_worth_a_box(found))
    box = {"kind": "function", "label": label, "sub": f"{file.rpartition('/')[2]}:{first}", "lines": [first]}
    box["module"] = module_of(file)
    if left_out:
        box["sub"] += f" · {left_out} small call{'s' if left_out > 1 else ''} not shown"
    circles = db.execute("SELECT id FROM loops WHERE node = ? AND kind = 'recursion' ORDER BY id", (node,))
    if opens := [f"lp-{loop}" for (loop,) in circles]:
        box["opens"] = opens
    picture = f"fn-{node}"
    drawing = _Drawing(picture)
    drawing.place(Item((0,), LOOP, box, items), 0, 0, "fn")
    graph = {"id": picture, "title": label, "layer": "L2", "kind": "function", "file": file}
    graph.update(start_line=first, end_line=last)
    return {"graph": graph, "nodes": drawing.nodes, "edges": drawing.edges}


def _worth_a_box(items):
    """
    Leave out what the language itself offers, unless something that matters runs inside it.

    Parameters
    ----------
    items : list of Item
        The items.

    Returns
    -------
    list of Item
        The ones to draw.
    """
    kept = [item._replace(children=_worth_a_box(item.children)) for item in items]
    return [item for item in kept if item.weight > SMALL or item.children]


def _merged(items):
    """
    Make one box of the same call written more than once in one place.

    Parameters
    ----------
    items : list of Item
        The items.

    Returns
    -------
    list of Item
        Each call once, where it is written first, with all its lines.
    """
    kept = {}
    for item in items:
        item = item._replace(children=_merged(item.children))
        box = item.box
        alone = item.children or box["kind"] != "step"
        key = item.order if alone else (box["label"], box.get("same_as"), box.get("module"), *box.get("tags", ()))
        if key in kept:
            first = kept[key].box
            lines = [*first["lines"], *box["lines"]]
            times = f"{len(lines)} times, from {lines_label(lines[0])}"
            before = first["sub"].rpartition(" · ")[0]
            kept[key] = kept[key]._replace(box={**first, "lines": lines, "sub": f"{before} · {times}" if before else times})
        else:
            kept[key] = item
    return list(kept.values())


def _fitted(items, most, depth):
    """
    Leave out what matters least where there is too much, and say how much that was.

    Parameters
    ----------
    items : list of Item
        The items.
    most : int
        How many boxes one box may lead to.
    depth : int
        How many columns there are for them.

    Returns
    -------
    list of Item
        The items to draw. A loop always stays, so that its picture can be opened.
    """
    if depth == 1:
        items = [part for item in items for part in _flat(item)]
    else:
        items = [item._replace(children=_fitted(item.children, most, depth - 1)) for item in items]
    if len(items) <= most:
        return items
    ranked = sorted(items, key=lambda item: (-_heaviest(item), item.order))
    kept, rest = ranked[: most - 1], ranked[most - 1 :]
    kept += [item for item in rest if _heaviest(item) == LOOP]
    rest = [item for item in rest if _heaviest(item) < LOOP]
    if rest:
        lines = sorted({line for item in rest for line in item.box["lines"]})
        box = {"kind": "step", "label": f"{_count(rest)} more calls", "sub": lines_label(lines[0], lines[-1]), "lines": lines}
        kept.append(Item((float("inf"),), SMALL, box, []))
    return sorted(kept, key=lambda item: item.order)


def _flat(item):
    """
    Put an item in the last column. What is inside it has no column left.

    Parameters
    ----------
    item : Item
        The item.

    Returns
    -------
    list of Item
        The item with a note of how much is inside, and then the loops inside it.
    """
    loops, waiting = [], [*item.children]
    while waiting:
        part = waiting.pop(0)
        if part.weight == LOOP:
            loops.append(part)
        waiting = [*part.children, *waiting]
    hidden = _count(item.children) - len(loops)
    box = {**item.box}
    if hidden:
        box["sub"] += f" · {hidden} more inside"
        if "inner" in box:
            box.setdefault("same_as", box["inner"])
    return [item._replace(box=box, children=[]), *(part._replace(children=[]) for part in loops)]


def _heaviest(item):
    """
    Say how much an item matters, with what is inside it.

    Parameters
    ----------
    item : Item
        The item.

    Returns
    -------
    int
        The greatest weight in it.
    """
    return max([item.weight, *map(_heaviest, item.children)])


def _count(items):
    """
    Count items at every depth.

    Parameters
    ----------
    items : list of Item
        The items.

    Returns
    -------
    int
        How many there are.
    """
    return sum(1 + _count(item.children) for item in items)


def _rows(items):
    """
    Count the rows that items take up.

    Parameters
    ----------
    items : list of Item
        The items.

    Returns
    -------
    int
        One for each item with nothing inside it.
    """
    return sum(_rows(item.children) or 1 for item in items)


class _Drawing:
    """
    The boxes and wires of one picture.

    Parameters
    ----------
    picture : str
        The picture's id.

    Attributes
    ----------
    nodes, edges : list of dict
        The boxes and the wires so far, as graph.json holds them.
    """

    def __init__(self, picture):
        self.ids, self.nodes, self.edges = Ids(picture), [], []

    def place(self, item, column, row, name=None):
        """
        Draw an item and everything in it.

        Parameters
        ----------
        item : Item
            The item.
        column, row : int
            Where the first of its boxes may go.
        name : str, optional
            What to make its box's id of. By default, its label.

        Returns
        -------
        str
            Its box's id.
        int
            The first row below it.

        Notes
        -----
        A box stands beside the middle one of the boxes it leads to.
        """
        box = {"id": self.ids.new(name or item.box["label"]), **item.box}
        box.pop("inner", None)
        self.nodes.append(box)
        end, rows = row, []
        for child in item.children:
            wire = {"from": box["id"], "to": None, "kind": "next", "source": "static"}
            self.edges.append(wire)
            at = len(self.nodes)
            wire["to"], end = self.place(child, column + 1, end)
            rows.append(self.nodes[at]["pos"]["y"])
        box["pos"] = {"x": column, "y": rows[(len(rows) - 1) // 2] if rows else row}
        if box.get("same_as") == self.nodes[0]["id"]:  # a call to the function itself
            del box["same_as"]
            back = {"from": box["id"], "to": self.nodes[0]["id"], "kind": "back", "source": "static", "label": "calls itself"}
            self.edges.append(back)
        return box["id"], max(end, row + 1)
