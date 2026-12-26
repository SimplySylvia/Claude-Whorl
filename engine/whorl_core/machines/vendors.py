"""Find where the code asks for a state that Stripe keeps, and draw Stripe's own states with those places."""

import re

from ..entries.find import TESTS
from ..facts.seen import Clue
from ..facts.syntax import given, text, unquoted, unwrapped
from ..facts.variables import FUNCTIONS
from ..layout.arrange import arrange
from ..layout.folders import counted
from ..rules.clues import clues
from ..rules.states import uses
from .stripe import STRIPE

IMPORTS = re.compile(r"""\bfrom\s+["'][^"']*stripe[^"']*["']""", re.I)
"""A file that gets something from Stripe's library, or from the app's own module for it."""

EVENTS = {event: (vendor, state) for vendor in STRIPE for event, state in vendor.events.items()}
"""What each event tells."""

TYPED = {f"Stripe.{vendor.kind}": vendor for vendor in STRIPE}
"""Each by the name of its type."""


def look_at_vendors(seen):
    """
    Find each place that asks for a state of Stripe's, by its name or by the event that tells it.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each: ``vendor``, the id of the machine, and ``state``.
    """
    known = IMPORTS.search(text(seen.root)) is not None
    for function, node in seen.functions:
        for vendor, value in _asked(seen, node, known):
            yield Clue(function, None, {"vendor": vendor.id, "state": _state(value, vendor)}, [value.start_point.row + 1])


def _asked(seen, function, known):
    """
    Go through the places of one function.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.
    function : tree_sitter.Node
        The function.
    known : bool
        Whether the file has to do with Stripe.

    Yields
    ------
    tuple of (stripe.Vendor, tree_sitter.Node)
        The machine, and the text that names a state or an event.
    """
    for value, other, sets in uses(function):
        for asked, name in ((value, other), (other, value)):
            name = unwrapped(name)
            if sets or name.type != "string":
                continue
            vendor = EVENTS[unquoted(name)][0] if unquoted(name) in EVENTS else known and _kept_by(seen, unwrapped(asked))
            if vendor and _state(name, vendor):
                yield vendor, name
    if not known:
        return
    waiting = [function]
    while waiting:
        node = waiting.pop()
        vendor, names = _listed(seen, node)
        yield from ((vendor, name) for name in names if vendor and _state(name, vendor))
        if node == function or node.type not in FUNCTIONS:
            waiting.extend(reversed(node.named_children))


def _state(name, vendor):
    """
    Read the state that a text stands for.

    Parameters
    ----------
    name : tree_sitter.Node
        The text.
    vendor : stripe.Vendor
        The machine.

    Returns
    -------
    str or None
        The state. None when the machine has none of that name.
    """
    said = unquoted(name)
    return said if said in vendor.states else vendor.events.get(said)


def _kept_by(seen, value):
    """
    Tell whether a value is a state of Stripe's.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file, which has to do with Stripe.
    value : tree_sitter.Node
        The value.

    Returns
    -------
    stripe.Vendor or None
        The machine. When the code gives a type, that decides. Else the name does, as in ``updatedSubscription.status``.
    """
    owner = value
    if value.type == "member_expression":
        if text(value.child_by_field_name("property")) != "status":
            return None
        owner = unwrapped(value.child_by_field_name("object"))
    if owner.type == "identifier":
        kind, field = seen.variables.stated(owner)
        if kind is not None and (field is None or owner == value):  # ``{ subscription }: Options`` says nothing of its type
            return next((one for name, one in TYPED.items() if _is_state(text(kind), name, field, owner == value)), None)
    if owner == value:
        return None
    name = re.split(r"\W+", text(owner))[-1].lower()
    return next((one for one in STRIPE if name.endswith(one.kind.lower())), None)


def _is_state(stated, name, field, alone):
    """
    Tell whether a type is that of a state.

    Parameters
    ----------
    stated : str
        The type, as the code has it.
    name : str
        The machine's type, such as ``Stripe.Subscription``.
    field : str or None
        The field of the type that the variable holds.
    alone : bool
        Whether the value is the variable itself, and not its ``status``.

    Returns
    -------
    bool
        Whether it is.
    """
    stated = stated.lstrip(": ")
    if alone and field != "status":
        return re.match(rf"""{re.escape(name)}(\.Status\b|\[["']status["']\])""", stated) is not None
    return re.fullmatch(rf"(Stripe\.Response<)?{re.escape(name)}>?(\s*\|\s*(null|undefined))*", stated) is not None


def _listed(seen, node):
    """
    Read a list of states.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.
    node : tree_sitter.Node
        A part of a function.

    Returns
    -------
    stripe.Vendor or None
        The machine.
    list of tree_sitter.Node
        The names, for a list whose type says what it holds, for ``["active", "trialing"].includes(subscription.status)``, and
        for ``match(subscription.status).with("active", …)``.
    """
    if node.type == "variable_declarator":
        said = text(node).partition("(")[0].partition("= [")[0]
        for name, vendor in TYPED.items():
            if f"{name}.Status" in said and "=>" not in said:
                return vendor, _texts(node.child_by_field_name("value"))
    called = node.child_by_field_name("function") if node.type == "call_expression" else None
    if called is None or called.type != "member_expression":
        return None, []
    way, on = text(called.child_by_field_name("property")), unwrapped(called.child_by_field_name("object"))
    if way == "includes" and on.type == "array" and given(node):
        return _kept_by(seen, unwrapped(given(node)[0])), _texts(on)
    if way == "with":
        while on is not None and on.type == "call_expression" and on.child_by_field_name("function").type == "member_expression":
            on = on.child_by_field_name("function").child_by_field_name("object")
        if on is not None and on.type == "call_expression" and text(on.child_by_field_name("function")) == "match" and given(on):
            return _kept_by(seen, unwrapped(given(on)[0])), [one for one in given(node) if one.type == "string"]
    return None, []


def _texts(node):
    """
    List the texts of a list.

    Parameters
    ----------
    node : tree_sitter.Node or None
        The list, or ``new Set([…])``.

    Returns
    -------
    list of tree_sitter.Node
        Those directly in it.
    """
    while node is not None and node.type != "array":
        inside = unwrapped(node)
        handed = given(inside) if inside.type == "new_expression" else [inside] if inside != node else []
        node = handed[0] if handed else None
    return [one for one in node.named_children if one.type == "string"] if node is not None else []


def draw_vendors(db, find):
    """
    Draw each machine that the code asks about.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    find : collections.abc.Callable
        Takes a clue and gives the id of the box that shows it, or None.

    Returns
    -------
    list of tuple of (dict, dict)
        The box for the list of states, without an id and a place, and the picture, as `diagram.draw_machine` gives one.
    """
    asked = {}
    for clue in clues(db, "machines"):
        if "vendor" in clue.data and not TESTS.search(clue.file):
            asked.setdefault(clue.data["vendor"], {}).setdefault(clue.data["state"], []).append(clue)
    return [(_row(vendor, asked[vendor.id], find), _draw(vendor, asked[vendor.id], find)) for vendor in STRIPE if vendor.id in asked]


def _row(vendor, asked, find):
    """
    Describe a machine for the list.

    Parameters
    ----------
    vendor : stripe.Vendor
        The machine.
    asked : dict of str to list of rules.clues.Kept
        The places that ask for each state.
    find : collections.abc.Callable
        As `draw_vendors` takes it.

    Returns
    -------
    dict
        Its box.
    """
    sub = f"{len(asked)} of {len(vendor.states)} asked for"
    return {"kind": "state", "label": f"Stripe {vendor.kind}", "sub": sub, "candidate": _told(vendor, vendor.states, asked, find)}


def _told(vendor, states, asked, find):
    """
    List the places that ask for some states.

    Parameters
    ----------
    vendor : stripe.Vendor
        The machine.
    states : collections.abc.Iterable of str
        The states.
    asked : dict of str to list of rules.clues.Kept
        The places that ask for each state.
    find : collections.abc.Callable
        As `draw_vendors` takes it.

    Returns
    -------
    dict
        A box's ``candidate``, as graph.json holds it.
    """
    rows = {}
    for state in states:
        for clue in asked.get(state, ()):
            node, at = find(clue), f"{clue.file}:{clue.lines[0]}"
            rows[state, at] = {"at": at, "does": "compares", "state": state} | ({"node": node} if node else {})
    return {"vendor": {"name": "Stripe", "told": vendor.told}, "states": list(states), "uses": list(rows.values())}


def _draw(vendor, asked, find):
    """
    Draw one machine.

    Parameters
    ----------
    vendor : stripe.Vendor
        The machine.
    asked : dict of str to list of rules.clues.Kept
        The places that ask for each state.
    find : collections.abc.Callable
        As `draw_vendors` takes it.

    Returns
    -------
    dict
        ``graph``, ``nodes``, ``edges`` and ``machine``, as graph.json holds them.
    """
    id = f"st-stripe-{vendor.id}"
    order = list(vendor.states)
    order.insert(1, "*")
    places = arrange(order, [(start, end) for start, end, _ in sorted(vendor.moves, key=lambda move: move[0] == "*")])
    nodes, edges = [], []
    for state in order:
        box = {"id": f"{id}#{state}", "kind": "state", "label": state, "sub": "whatever it is before"}
        if state == "*":
            box["label"] = "any state"
        else:
            told = _told(vendor, [state], asked, find)
            count = len(told["uses"])
            said = f"asked in {counted(count, 'place')}" if count else "not named here"
            box["sub"] = f"{said} · {vendor.states[state]}"
            box["candidate"] = told
        nodes.append(box | {"pos": {"x": places[state][0], "y": places[state][1]}})
    for start, end, why in vendor.moves:
        back = {"returns": True} if places[end][0] <= places[start][0] else {}
        edges.append({"from": f"{id}#{start}", "to": f"{id}#{end}", "kind": "transition", "source": "static", "label": why} | back)
    unasked = len(vendor.states) - len(asked)
    note = f"From {vendor.told}" + (f" · {counted(unasked, 'state')} not named in this code" if unasked else "")
    graph = {"id": id, "title": f"Stripe {vendor.kind}", "layer": "L1", "kind": "states", "note": note}
    made = {
        "id": id,
        "carrier": f"Stripe {vendor.kind}",
        "vendor": {"name": "Stripe", "told": vendor.told},
        "states": [{"name": state} | ({"terminal": True} if state in vendor.ends else {}) for state in vendor.states],
        "transitions": [
            {"from": start, "to": end, "writer": why, "guarded": True, "seen_in": "static"} for start, end, why in vendor.moves
        ],
    } | ({"initial": vendor.start} if vendor.start else {})
    if functions := _functions(asked, find):
        made["functions"] = functions
    return {"graph": graph, "nodes": nodes, "edges": edges, "machine": made}


def _functions(asked, find):
    """
    Say which states each function asks for.

    Parameters
    ----------
    asked : dict of str to list of rules.clues.Kept
        The places that ask for each state.
    find : collections.abc.Callable
        As `draw_vendors` takes it.

    Returns
    -------
    list of dict
        As graph.json's schema has a machine's ``functions``, by where they are.
    """
    asks = {}
    for state, clues_of in asked.items():
        for clue in clues_of:
            if node := find(clue):
                asks.setdefault((clue.file, node.partition("#")[0]), {})[state] = True
    made = []
    for (_, graph), states in sorted(asks.items()):
        shown = ", ".join(states)
        short = f"◆ asks for {shown if len(shown) < 26 else counted(len(states), 'state')}"
        made.append({"graph": graph, "summary": f"asks for {shown}", "short": short})
    return made
