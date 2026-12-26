"""Draw a state machine: its states, and the code that moves it from one to the next."""

import hashlib
import re

from ..layout.arrange import arrange
from ..layout.contents import drawn_in
from ..layout.folders import counted
from .moves import ANY, chart

MOST = 24
"""How many states a picture holds. More can't be told apart on one screen."""

ANYWHERE = "*"
"""The id of the box that stands for every state."""

EVENT = re.compile(r"<(on[A-Z]\w*)>")
"""How a function is named that is handed over to run when something happens."""

NO_CHECK = ("useState", "let", "loop", "flags")
"""Kinds of values that aren't told off for a move that starts anywhere: a click only happens on what is on the screen."""


def draw_machine(db, machine, pictures, find):
    """
    Draw one machine.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    machine : score.Machine
        The machine.
    pictures : dict of str to dict
        The picture of each function, by its id.
    find : collections.abc.Callable
        Takes a use, and gives the id of the box that stands for it, or None.

    Returns
    -------
    dict or None
        ``graph``, ``nodes``, ``edges`` and ``machine``, as graph.json holds them. None when no move of it is known.
    """
    carrier, drawn = machine.carrier, chart(machine.carrier)
    if not drawn.moves:
        return None
    id = "st-" + hashlib.sha256(f"{carrier.kind} {carrier.file} {carrier.name}".encode()).hexdigest()[:16]
    moving = {state for move in drawn.moves for state in (move.start, move.end)} | {drawn.start}
    states = sorted(drawn.states, key=lambda state: state not in moving)[:MOST]
    names = _ids(states)
    graph = {"id": id, "title": carrier.name, "layer": "L1", "kind": "states", "seed": f"{carrier.file}:{carrier.line}"}
    if len(drawn.states) > MOST:
        graph["note"] = f"{counted(len(drawn.states) - MOST, 'more state')} not drawn"
    wires = _wires(db, drawn, names, carrier.kind)
    order = [names[state] for state in states]
    order.sort(key=lambda name: name != names.get(drawn.start))
    if any(start == ANYWHERE for start, _ in wires):
        order.insert(1 if drawn.start in names else 0, ANYWHERE)
    places = arrange(order, sorted(wires, key=lambda wire: wire[0] == ANYWHERE))
    labels = {name: state for state, name in names.items()}
    nodes = [_box(id, name, labels.get(name), drawn, places[name]) for name in order]
    edges = [
        {"from": f"{id}#{start}", "to": f"{id}#{end}", "kind": "transition", "source": "static", "label": label}
        | ({"returns": True} if places[end][0] <= places[start][0] else {})
        for (start, end), (label, _) in wires.items()
    ]
    return {"graph": graph, "nodes": nodes, "edges": edges, "machine": _machine(id, machine, drawn, names, wires, find, (db, pictures))}


def _ids(states):
    """
    Give each state an id.

    Parameters
    ----------
    states : list of str
        The states.

    Returns
    -------
    dict of str to str
        The id of each, which is its name where that can be one.
    """
    names = {}
    for state in states:
        name = re.sub(r"[#\s]+", "_", plain(state)) or "empty"
        while name in names.values() or name == ANYWHERE:
            name += "_"
        names[state] = name
    return names


def plain(state):
    """
    Write a state as a person reads it.

    Parameters
    ----------
    state : str
        The state, as the code has it.

    Returns
    -------
    str
        Without quotes. ``Status.Paid`` is only ``Paid``.
    """
    return state.strip("\"'`") if state[0] in "\"'`" else state.rpartition(".")[2]


def _wires(db, drawn, names, kind):
    """
    Join the moves between the same two states.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    drawn : moves.Chart
        The machine.
    names : dict of str to str
        The id of each state that is drawn.
    kind : str
        The kind of value.

    Returns
    -------
    dict of tuple of (str, str) to tuple of (str, bool)
        What each wire says, and whether the code looks at the state first. By the ids it joins.
    """
    joined = {}
    for move in drawn.moves:
        if move.end in names and (move.start is ANY or move.start in names):
            joined.setdefault((names.get(move.start, ANYWHERE), names[move.end]), []).append(move)
    wires = {}
    for ends, moves in joined.items():
        writers = list(dict.fromkeys(writer(db, use.node) for move in moves for use in move.uses))
        label = ", ".join(writers) if len(writers) < 3 else f"{len(writers)} functions"
        never = {state for state in moves[0].never if all(state in move.never for move in moves)}
        if ends[0] == ANYWHERE and never:
            label += f" · unless {' or '.join(sorted(plain(state) for state in never))}"
        wires[ends] = label, kind in NO_CHECK or all(move.checked for move in moves)
    return wires


def writer(db, node):
    """
    Name the function that a person knows some code by.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        A function's id.

    Returns
    -------
    str
        Such as ``pay()``. For a function without a name, what it is handed to when that says when it runs, such as ``onClick``,
        and else the one around it. A file for code outside all.
    """
    [(name, file)] = db.execute("SELECT name, file FROM nodes WHERE id = ?", (node,))
    for part in reversed(name.split("/")):
        if event := EVENT.match(part):
            return event[1]
        if not part.startswith("<"):
            return f"{part.partition('~')[0]}()"
    return file.rpartition("/")[2]


def _box(id, name, state, drawn, place):
    """
    Describe a state.

    Parameters
    ----------
    id : str
        The picture's id.
    name : str
        The state's id.
    state : str or None
        The state. None for the box that stands for all.
    drawn : moves.Chart
        The machine.
    place : tuple of (int, int)
        Its column and row.

    Returns
    -------
    dict
        The box.
    """
    said = {state in drawn.dead: "never set", state in drawn.ends: "the end", state in drawn.unknown: "not in the type"}
    sub = "starts here" if state is not None and state == drawn.start else said.get(True, "")
    box = {"id": f"{id}#{name}", "kind": "state", "label": "any state" if state is None else plain(state) or "(empty)"}
    if state is None:
        sub = "whatever it is before"
    return box | ({"sub": sub} if sub else {}) | {"pos": {"x": place[0], "y": place[1]}}


def _machine(id, machine, drawn, names, wires, find, where):
    """
    Describe a machine for the page.

    Parameters
    ----------
    id : str
        The picture's id.
    machine : score.Machine
        The machine.
    drawn : moves.Chart
        Its moves.
    names : dict of str to str
        The id of each state that is drawn.
    wires : dict
        From `_wires`.
    find : collections.abc.Callable
        As `draw_machine` takes it.
    where : tuple of (sqlite3.Connection, dict)
        The store, and the pictures of the functions.

    Returns
    -------
    dict
        As graph.json's schema has a ``machine``.
    """
    states = []
    for state, name in names.items():
        marks = {"terminal": state in drawn.ends, "dead": state in drawn.dead, "unknown": state in drawn.unknown}
        states.append({"name": name, **{mark: True for mark, there in marks.items() if there}})
    made = {
        "id": id,
        "carrier": machine.carrier.name,
        "score": machine.score,
        "score_why": machine.why,
        "states": states,
        "transitions": [
            {"from": start, "to": end, "writer": label, "guarded": checked, "seen_in": "static"}
            for (start, end), (label, checked) in wires.items()
        ],
    }
    if drawn.start in names:
        made["initial"] = names[drawn.start]
    sets = [use for use in machine.carrier.uses if use.how != "compares" and use.state in names]
    if writers := [one for use in sets if (one := _writer(use, names, machine, find))]:
        made["writers"] = list({one["node"]: one for one in reversed(writers)}.values())[::-1]
    if functions := _functions(machine.carrier, names, *where):
        made["functions"] = functions
    if machine.carrier.kind == "flags":
        made["flags"] = _grid(machine.carrier, drawn)
    return made


def _writer(use, names, machine, find):
    """
    Describe a place that sets a state.

    Parameters
    ----------
    use : carriers.Use
        The place.
    names : dict of str to str
        The id of each state that is drawn.
    machine : score.Machine
        The machine.
    find : collections.abc.Callable
        As `draw_machine` takes it.

    Returns
    -------
    dict or None
        As graph.json's schema has one of a machine's ``writers``. None when no picture shows it.
    """
    node = find(use)
    if not node:
        return None
    made = {"node": node, "to": names[use.state], "at": f"{use.file}:{use.line}"}
    if use.how == "sets" and use.only:
        made["from"] = " | ".join(names.get(state, plain(state)) for state in use.only)
    elif use.how == "sets" and not use.never and machine.carrier.kind not in NO_CHECK:
        made["from"] = "*"
    return made


def _functions(carrier, names, db, pictures):
    """
    Say what each function does with a machine.

    Parameters
    ----------
    carrier : carriers.Carrier
        The value.
    names : dict of str to str
        The id of each state that is drawn.
    db : sqlite3.Connection
        The store.
    pictures : dict of str to dict
        The picture of each function, by its id.

    Returns
    -------
    list of dict
        As graph.json's schema has a machine's ``functions``. Only those that set it, by their order in the code.
    """
    sets, looks = {}, {}
    for use in carrier.uses:
        id = f"fn-{drawn_in(db, use.node)}"
        if id in pictures and use.state in names:
            (looks if use.how == "compares" else sets).setdefault(id, {})[plain(use.state)] = True
    made = []
    for id, states in sets.items():
        seen = list(looks.get(id, ()))
        shown = ", ".join(states) if len(states) < 4 else counted(len(states), "state")
        short = f"◆ sets {shown}" if len(shown) < 30 else f"◆ sets {counted(len(states), 'state')}"
        summary = f"sets {', '.join(states)} · looks for {', '.join(seen) or 'none'}"
        made.append({"graph": id, "summary": summary, "short": short})
    return made


def _grid(carrier, drawn):
    """
    List the combinations that the code gives to flags.

    Parameters
    ----------
    carrier : carriers.Carrier
        The flags.
    drawn : moves.Chart
        Their moves.

    Returns
    -------
    dict
        ``names``, and ``rows`` with ``on``, ``off`` or ``as it was`` for each flag, and what its box is called.
    """
    rows = []
    for state in drawn.states:
        told = dict(part.rsplit(" ", 1) for part in state.split(", "))
        rows.append([*(told.get(flag, "as it was") for flag in carrier.declared), plain(state)])
    return {"names": list(carrier.declared), "rows": rows}
