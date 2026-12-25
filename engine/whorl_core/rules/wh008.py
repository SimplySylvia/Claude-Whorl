"""WH008: functions that always call themselves again, so they never come back."""

import hashlib
import json

from ..facts.seen import Clue
from ..facts.variables import FUNCTIONS
from ..layout.loop import draw_loop
from .clues import clues
from .rule import Hit, Rule
from .slow import chain

LEAVES = {"return_statement", "throw_statement", "break_statement", "continue_statement", "yield_expression"}
"""What can lead past the code that follows."""

MAYBE = {"binary_expression": {"&&", "||", "??"}, "augmented_assignment_expression": {"&&=", "||=", "??="}}
"""Code whose right side only runs for some values, with the operators that do so."""

LATER = {*FUNCTIONS, "class_declaration", "class"}
"""Code that doesn't run where it stands."""


def _look(seen):
    """
    Find the calls that a function makes on every way through it, and that may lead back to it.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each function in a file that calls a function of its own name, or one that does so in turn.
    """
    always = {}
    for function, node in seen.functions:
        body = node.child_by_field_name("body")
        if body is None or any(child.type == "*" for child in node.children) or node.type.startswith("generator"):
            continue  # what a generator does waits until somebody asks for it
        ids = {}
        _always(body, ids)
        found = {number: ids[call.id] for number, call in seen.calls.get(function, ()) if call.id in ids}
        if found:
            always[function] = found
    leads = {}
    for function, found in always.items():
        leads.setdefault(_last(function), set()).update(found.values())
    for function, found in always.items():
        back = sorted(number for number, name in found.items() if _last(function) in _reached(leads, name))
        if back:
            yield Clue(function, None, {"calls": back})


def _last(function):
    """
    Get the name that a call uses for a function.

    Parameters
    ----------
    function : str
        Its full name, such as ``Tree.walk~2``.

    Returns
    -------
    str
        For example ``walk``.
    """
    return function.rpartition("/")[2].rpartition(".")[2].partition("~")[0]


def _reached(leads, name):
    """
    Follow names from one function to the next.

    Parameters
    ----------
    leads : dict of str to set of str
        What the functions of each name always call.
    name : str
        Where to start.

    Returns
    -------
    set of str
        Every name on the way, the first one too.
    """
    found, waiting = set(), [name]
    while waiting:
        name = waiting.pop()
        if name not in found:
            found.add(name)
            waiting.extend(leads.get(name, ()))
    return found


def _always(node, ids):
    """
    Gather the calls that surely run when some code does.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.
    ids : dict of int to str
        Where to put them: the last name each calls, by its node's id.

    Returns
    -------
    bool
        Whether the code after it surely runs too, as far as this code decides.
    """
    kind = node.type
    if kind in LATER:
        return True
    if kind in ("if_statement", "ternary_expression"):
        return _branch(node, ids)
    if kind == "try_statement":  # an error on the way may lead around the rest of it
        last = node.child_by_field_name("finalizer")
        if last is not None:
            _always(last, ids)
        return not _may_leave(node)
    parts = node.named_children
    if kind in MAYBE and node.child_by_field_name("operator").type in MAYBE[kind]:
        parts = [node.child_by_field_name("left")]
    elif kind in ("while_statement", "for_statement", "for_in_statement", "switch_statement"):
        first = {"for_statement": "initializer", "for_in_statement": "right", "switch_statement": "value"}.get(kind, "condition")
        parts = [part for part in (node.child_by_field_name(first), node.child_by_field_name("condition")) if part is not None]
        for part in parts:
            _always(part, ids)
        return not _may_leave(node)
    for part in parts:
        if not _always(part, ids):
            return False
    if kind == "call_expression" and not any(child.type == "optional_chain" for child in node.children):
        ids[node.id] = chain(node)[-1]
    return kind not in LEAVES


def _branch(node, ids):
    """
    Gather what both sides of a branch surely call.

    Parameters
    ----------
    node : tree_sitter.Node
        An ``if`` or an ``a ? b : c``.
    ids : dict of int to str
        As in `_always`.

    Returns
    -------
    bool
        As in `_always`.
    """
    _always(node.child_by_field_name("condition"), ids)
    sides = [node.child_by_field_name("consequence"), node.child_by_field_name("alternative")]
    if None in sides:
        return not _may_leave(node)
    found = [{}, {}]
    goes_on = [_always(side, calls) for side, calls in zip(sides, found)]
    both = set(found[0].values()) & set(found[1].values())
    ids.update({call: name for side in found for call, name in side.items() if name in both})
    return all(goes_on) and not _may_leave(node)


def _may_leave(node):
    """
    Tell whether some code may lead past what follows it.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    bool
        Whether a ``return``, a ``throw`` or alike is in it.
    """
    waiting = [node]
    while waiting:
        node = waiting.pop()
        if node.type in LEAVES:
            return True
        if node.type not in LATER:
            waiting.extend(node.named_children)
    return False


def _hits(db):
    """
    Find the recursions where every function on the way round always calls the next.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each.
    """
    always = {clue.node: clue.data["calls"] for clue in clues(db, "WH008")}
    loops = (
        "SELECT l.id, l.circle FROM loops l JOIN nodes n ON n.id = l.node"
        " WHERE l.kind = 'recursion' ORDER BY n.file, n.first_line, l.id"
    )
    for loop, circle in db.execute(loops).fetchall():
        circle = json.loads(circle)
        calls = [_call(db, node, to, always.get(node, ())) for node, to in zip(circle, [*circle[1:], circle[0]])]
        if None not in calls:
            yield _hit(db, loop, calls)


def _call(db, node, to, always):
    """
    Find a call from one function to another that is made on every way through.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node, to : str
        The two functions' ids.
    always : list of int
        The numbers of the calls that the first always makes.

    Returns
    -------
    tuple or None
        The file, the line, the name it calls and the function's hash.
    """
    rows = db.execute(
        "SELECT c.number, n.file, c.line, c.name, n.hash FROM calls c JOIN nodes n ON n.id = c.caller"
        " WHERE c.caller = ? AND c.to_node = ? AND c.how = 'call' ORDER BY c.number",
        (node, to),
    )
    return next((call for number, *call in rows if number in always), None)


def _hit(db, loop, calls):
    """
    Show the way round.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    loop : str
        The recursion's id.
    calls : list of tuple
        For each function on the way, what `_call` gives.

    Returns
    -------
    rule.Hit
        The hit.
    """
    picture = draw_loop(db, loop)
    path, marks, why = [], [], []
    boxes = picture["nodes"][-1:] if len(calls) == 1 else picture["nodes"]
    for box, (file, line, name, _) in zip(boxes, calls, strict=True):
        path.append((box["id"], f"always calls {name}"))
        marks.append({"file": file, "line": line, "kind": "cause", "step": len(path), "note": "every way through leads here"})
        why.append(f"No return or branch comes before the call of {name} ({file}:{line}).")
    code = hashlib.sha256("\0".join(code for *_, code in calls).encode()).hexdigest()[:16]
    return Hit(picture, path, why, marks, code=code)


RULE = Rule(
    "WH008",
    "Recursion with no base case",
    "high",
    (
        "A function it calls on the way may throw, and so end it.",
        "A function that waits before it calls itself may be meant to go on for as long as the program runs.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
