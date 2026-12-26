"""List what is in a function, in code order: its calls, its loops, and the functions made in it."""

import json
from collections import Counter
from typing import NamedTuple

from .words import EVERYDAY, EVERYDAY_PYTHON, TIMERS, call_label, call_tags, function_label, lines_label, loop_label

LOOP, OWN, OUTSIDE, UNKNOWN, SMALL = 4, 3, 2, 1, 0
"""How much something matters when there isn't room for all of it: a loop, the repo's own code, what reaches out of it, a call
that isn't resolved, and what the language itself offers."""


class Item(NamedTuple):
    """
    Something in a function that may get a box.

    Attributes
    ----------
    order : tuple of int
        Its place in the code.
    weight : int
        How much it matters, from `SMALL` to `LOOP`.
    box : dict
        The box, without an id and a place.
    children : list of Item
        What runs inside it.
    call : tuple of (str, str, int) or None
        For a call: its name, where it leads, and whether it is awaited.
    """

    order: tuple
    weight: int
    box: dict
    children: list
    call: tuple | None = None


def contents(db, node):
    """
    List what is in a function, with what is inside each thing.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        The function's id.

    Returns
    -------
    list of Item
        In code order. The code of a function that is handed to a call is inside that call, unless it stands alone. A function that is only made here,
        and that nothing here calls, is listed too.
    """
    items, inside = _loops(db, node)
    handed, made = {}, []
    functions = "SELECT id, file, name, loop, handed, first_line FROM nodes WHERE around = ? ORDER BY first_line, name"
    for inner in db.execute(functions, (node,)).fetchall():
        if inner[4] is None:
            made.append(inner)
        else:
            handed.setdefault(inner[4], []).append(inner)
    file, name = db.execute("SELECT file, name FROM nodes WHERE id = ?", (node,)).fetchone()
    top, everyday = name == "<file>", EVERYDAY_PYTHON if file.endswith(".py") else EVERYDAY
    calls = "SELECT number, name, how, await, loop, line, leads, to_node, to_file, to_name FROM calls WHERE caller = ?"
    called = set()
    for number, name, how, waits, loop, line, *lead in db.execute(calls + " ORDER BY number", (node,)).fetchall():
        called.add(lead[1])
        item = _call(name, how, waits, lead, (line, 1, number), everyday)
        inner = handed.get(number, [])
        if len(inner) == 1 and _stands_alone(top, inner[0][2]):
            item.box.setdefault("same_as", root_box(inner[0][0]))
            if not top:  # const save = useCallback(() => …)
                item.box.update(kind="function", label=function_label(*inner[0][1:3]), sub=f"{name} · {lines_label(line)}")
            item = item._replace(weight=OWN)
        else:
            item.children.extend(child for function in inner for child in contents(db, function[0]))
            if len(inner) == 1:
                item.box["inner"] = root_box(inner[0][0])
        (items if loop is None else inside[loop].children).append(item)
    for inner, file, name, loop, _, line in made:
        if not top and inner not in called:
            box = {"kind": "function", "label": function_label(file, name), "sub": f"made here · {lines_label(line)}"}
            box.update(lines=[line], same_as=root_box(inner))
            (items if loop is None else inside[loop].children).append(Item((line, 2, 0), UNKNOWN, box, []))
    _sort(items)
    return items


def root_box(node):
    """
    Name the box a function's picture starts with.

    Parameters
    ----------
    node : str
        The function's id.

    Returns
    -------
    str
        The box's id.
    """
    return f"fn-{node}#fn"


def drawn_in(db, node):
    """
    Find the function whose picture shows a function's code.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        A function's id.

    Returns
    -------
    str
        The function's own id, or that of the one around it when it is only handed to a call there.
    """
    while True:
        around, handed, own = db.execute("SELECT around, handed, name FROM nodes WHERE id = ?", (node,)).fetchone()
        if handed is None:
            return node
        others = db.execute("SELECT count(*) FROM nodes WHERE around = ? AND handed = ?", (around, handed)).fetchone()[0]
        name = db.execute("SELECT name FROM nodes WHERE id = ?", (around,)).fetchone()[0]
        if others == 1 and _stands_alone(name == "<file>", own):
            return node
        node = around


def owners(db):
    """
    Find for every function the one whose picture shows its code.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    dict of str to str
        What `drawn_in` says of each function, by its id.
    """
    rows = {row[0]: row[1:] for row in db.execute("SELECT id, around, handed, name FROM nodes")}
    together = Counter((around, handed) for around, handed, _ in rows.values() if handed is not None)
    found = {}
    for node in rows:
        at = node
        while True:
            around, handed, own = rows[at]
            if handed is None or (together[around, handed] == 1 and _stands_alone(rows[around][2] == "<file>", own)):
                break
            at = around
        found[node] = at
    return found


def _stands_alone(top, name):
    """
    Tell whether a function that is handed to a call is a picture of its own.

    Parameters
    ----------
    top : bool
        Whether the call is outside every function, as in ``app.get("/", () => …)``.
    name : str
        The function's full name.

    Returns
    -------
    bool
        Whether it is. A function with a name of its own is too, as in ``const save = useCallback(() => …)``.
    """
    return top or not name.rpartition("/")[2].startswith("<")


def module_of(file):
    """
    Name the module a file is in.

    Parameters
    ----------
    file : str
        The file.

    Returns
    -------
    str
        Its folder, with a ``/`` at the end.
    """
    return (file.rpartition("/")[0] or ".") + "/"


def _loops(db, node):
    """
    Make the items of a function's loops.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        The function's id.

    Returns
    -------
    items : list of Item
        The loops that are in no other loop. Each holds the loops inside it.
    inside : dict of int to Item
        Every loop, by its number.
    """
    items, inside = [], {}
    loops = "SELECT id, kind, number, inside, written, first_line, blocks FROM loops WHERE node = ? AND number IS NOT NULL"
    for loop_id, kind, number, around, written, line, blocks in db.execute(loops + " ORDER BY number", (node,)):
        box = {"kind": "loop-head", "label": loop_label(written, json.loads(blocks)[0]["text"])}
        box.update(sub=f"{kind} · {lines_label(line)}", lines=[line])
        # A loop inside another is opened from that one's picture. From here, a link leads to it.
        box.update({"opens": [f"lp-{loop_id}"]} if around is None else {"same_as": f"lp-{loop_id}#head"})
        inside[number] = Item((line, 0, number), LOOP, box, [])
        (items if around is None else inside[around].children).append(inside[number])
    return items, inside


def _call(name, how, waits, lead, order, everyday):
    """
    Make the item of a call.

    Parameters
    ----------
    name : str
        What it calls, as the facts have it.
    how : str
        ``call``, ``new`` or ``jsx``.
    waits : int
        Whether it is awaited.
    lead : list
        Where it leads: the kind, the function's id, the file and the name.
    order : tuple of int
        Its place in the code, which starts with its line.
    everyday : frozenset of str
        The methods of lists, texts and dates in the file's language.

    Returns
    -------
    Item
        The item, with nothing in it yet.
    """
    kind, target, file, to = lead
    box = {"kind": "step", "label": call_label(name, how), "sub": lines_label(order[0]), "lines": [order[0]]}
    weight = {"function": OWN, "package": OUTSIDE, "builtin": SMALL}.get(kind, UNKNOWN)
    if kind == "function":
        box.update(sub=f"{file.rpartition('/')[2]} · {box['sub']}", module=module_of(file), same_as=root_box(target))
    elif kind == "package":
        box.update(sub=f"{to} · {box['sub']}", module=to)
    tags = call_tags(name, kind, waits)
    if tags:
        box["tags"] = tags
    if name == "fetch" or name in TIMERS or (waits and weight < OUTSIDE):
        weight = OUTSIDE
    elif kind == "unresolved" and name.rpartition(".")[2] in everyday:
        weight = SMALL
    return Item(order, weight, box, [], (name, kind, waits))


def _sort(items):
    """
    Put items in code order, at every depth.

    Parameters
    ----------
    items : list of Item
        The items.
    """
    items.sort(key=lambda item: item.order)
    for item in items:
        _sort(item.children)
