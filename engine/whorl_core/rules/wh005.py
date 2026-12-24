"""WH005: a slow call that every turn of a loop makes in the same way, when once would do."""

import re

from ..facts.seen import Clue
from ..facts.syntax import field, unwrapped
from ..facts.variables import FUNCTIONS
from ..layout.loop import draw_loop
from .boxes import box_at
from .clues import clues
from .rule import Hit, Rule
from .slow import ASKS, chain, outside, outside_by_name

LOOPS = {"for_statement", "for_in_statement", "while_statement", "do_statement"}
"""Loops as the syntax tree names them."""

HELPERS = {"eq", "ne", "and", "or", "not", "gt", "gte", "lt", "lte", "asc", "desc", "inArray", "isNull", "isNotNull", "count", "sql"}
"""Functions that only write part of a query, so they give the same thing for the same values."""

BRANCHES = {"if_statement", "ternary_expression", "switch_statement", "catch_clause", "binary_expression"}
"""Code that only some turns run a part of."""

KEEPS = re.compile(r"cache|memo", re.I)
"""Names of what keeps an answer for next time."""

DEEPEST = 4
"""How many functions of the repo a call is followed through."""


def _look(seen):
    """
    Find calls in a loop over a list that say the same thing in every turn.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each, with its number, and whether it surely asks something outside the program.
    """
    for function, number, loop in seen.loops:
        body = _body(loop)
        if body is None:
            continue
        inside = [(at, call) for at, call in seen.calls.get(function, ()) if body.start_byte <= call.start_byte < body.end_byte]
        for at, call in inside:
            waited = call.parent.type == "await_expression"
            sure = outside(call) == "asks" and (waited or chain(call)[-1].endswith("Sync"))
            if (sure or waited) and _nearest(call) == loop and _always(call, loop) and _is_same(call, loop, seen.variables):
                if any(_may_change(other, call if sure else None) for _, other in inside):
                    continue  # the answer may be different in the next turn
                yield Clue(function, number, {"call": at, "sure": sure}, [call.start_point.row + 1])


def _may_change(call, asking):
    """
    Tell whether a call in a loop may change what another one asks for.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.
    asking : tree_sitter.Node or None
        The one that asks. None when what it reaches isn't known here.

    Returns
    -------
    bool
        Whether it may. ``prisma.order.update`` doesn't change ``prisma.team``. A call that is waited for may do anything, unless
        its name says that it only asks.
    """
    what = outside(call)
    if what is None:
        return call.parent.type == "await_expression" and not ASKS.match(chain(call)[-1])
    if what == "asks":
        return False
    place = chain(call)[:-1]
    return asking is None or len(place) < 2 or place == chain(asking)[: len(place)]


def _body(loop):
    """
    Find what a loop does for each item of a list.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    tree_sitter.Node or None
        Its body. None when it doesn't go over a list: the next try or the next page may well ask the same again.
    """
    if loop.type == "for_statement":
        if ".length" not in (field(loop, "condition") or ""):
            return None
    elif loop.type != "for_in_statement" or any(child.type == "await" for child in loop.children):
        return None
    return loop.child_by_field_name("body")


def _nearest(node):
    """
    Find the loop that some code is in.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    tree_sitter.Node or None
        The innermost loop or function around it.
    """
    node = node.parent
    while node is not None and node.type not in LOOPS and node.type not in FUNCTIONS:
        node = node.parent
    return node


def _is_same(call, loop, variables):
    """
    Tell whether a call says the same thing in every turn.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.
    loop : tree_sitter.Node
        The loop.
    variables : variables.Variables
        The variables of the file.

    Returns
    -------
    bool
        False when it uses anything a turn may change, or calls something else that may answer differently each time.
    """
    waiting = [call]
    while waiting:
        node = waiting.pop()
        if node.type in FUNCTIONS or node.type in ("spread_element", "update_expression", "assignment_expression"):
            return False
        if node.type in ("identifier", "shorthand_property_identifier"):
            starts = node.start_byte == call.start_byte  # prisma.user.count() doesn't change what prisma gives
            if not variables.same_every_turn(node, loop, inside=not starts):
                return False
        if node.type in ("call_expression", "new_expression") and not _leads_to(node, call) and chain(node)[-1] not in HELPERS:
            return False
        waiting.extend(node.named_children)
    return True


def _leads_to(node, call):
    """
    Tell whether a call is an earlier part of another, as ``db.select()`` is of ``db.select().from(users)``.

    Parameters
    ----------
    node, call : tree_sitter.Node
        The two calls.

    Returns
    -------
    bool
        Whether it is, or is the same call.
    """
    while call is not None and call != node:
        call = unwrapped(call.child_by_field_name("function") or call.child_by_field_name("object"))
    return call is not None


def _always(call, loop):
    """
    Tell whether every turn that isn't cut short makes a call.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    bool
        False when it is in a branch, which few turns may take.
    """
    node = call.parent
    while node != loop:
        if node.type in BRANCHES:
            return False
        node = node.parent
    return True


def _hits(db):
    """
    Find the calls that reach outside the program and only ask for something, also through functions of the repo.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each call.
    """
    for clue in clues(db, "WH005"):
        row = "SELECT name, line, to_node FROM calls WHERE caller = ? AND number = ?"
        name, line, target = db.execute(row, (clue.node, clue.data["call"])).fetchone()
        if clue.data["sure"]:
            yield _hit(db, clue.loop, name, line, [])
        elif target and ASKS.match(name.rpartition(".")[2]) and (way := _asks(db, target, DEEPEST)):
            yield _hit(db, clue.loop, name, line, way)


def _asks(db, node, deepest):
    """
    Follow a function to where it asks for something outside the program.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        The function's id.
    deepest : int
        How many functions to follow.

    Returns
    -------
    list of str
        The calls on the way, each with its file and line. Empty when it doesn't get there, may keep the answer, or changes
        something on the way.
    """
    calls = db.execute(
        "SELECT c.name, c.line, c.to_node, n.file FROM calls c JOIN nodes n ON n.id = c.caller"
        " WHERE c.caller = ? ORDER BY c.number",
        (node,),
    ).fetchall()
    if any(KEEPS.search(name) for name, *_ in calls) or not calls:
        return []
    found = [outside_by_name(name.split(".")) for name, *_ in calls]
    if "tells" in found:
        return []
    if "asks" in found:
        name, line, _, file = calls[found.index("asks")]
        return [f"{name} ({file}:{line})"]
    for name, line, target, file in calls:
        if deepest > 1 and target and target != node and (way := _asks(db, target, deepest - 1)):
            return [f"{name} ({file}:{line})", *way]
    return []


def _hit(db, loop, name, line, way):
    """
    Show the call and where it ends up.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    loop : str
        The loop's id.
    name : str
        What the call calls.
    line : int
        Its line.
    way : list of str
        What `_asks` found. Empty when the call itself reaches outside.

    Returns
    -------
    rule.Hit
        The hit.
    """
    picture = draw_loop(db, loop)
    head = picture["nodes"][1]
    note = "the same in every turn"
    path = [(head["id"], f"{head['label']}: goes through a list"), (box_at(picture, line)["id"], f"{name}: {note}")]
    why = [f"Nothing in {name} (L{line}) changes from one turn to the next.", "Nothing else in the loop is seen to change what it asks for."]
    if way:
        why.append(f"It leads to {', then '.join(way)}.")
    marks = [{"line": line, "kind": "cause", "step": 2, "note": note}]
    marks.append({"line": head["lines"][0], "kind": "effect", "step": 1})
    return Hit(picture, path, why, marks, "med" if way else "high")


RULE = Rule(
    "WH005",
    "Slow call repeated in a loop when once would do",
    "med",
    (
        "What it asks for may be changed by something else while the loop runs, and the loop may want the newest answer.",
        "The answer may be kept somewhere Whorl doesn't see, so that only the first call is slow.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
