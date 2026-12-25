"""WH005: a slow call that every turn of a loop makes in the same way, when once would do."""

from ..facts.seen import Clue
from ..facts.syntax import unwrapped
from ..facts.variables import FUNCTIONS
from ..layout.loop import draw_loop
from .boxes import box_at
from .clues import clues
from .lists import around, every_time, list_body
from .rule import Hit, Rule
from .slow import ASKS, asks_through, chain, outside

HELPERS = {"eq", "ne", "and", "or", "not", "gt", "gte", "lt", "lte", "asc", "desc", "inArray", "isNull", "isNotNull", "count", "sql"}
"""Functions that only write part of a query, so they give the same thing for the same values."""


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
        body = list_body(loop)
        if body is None:
            continue
        inside = [(at, call) for at, call in seen.calls.get(function, ()) if body.start_byte <= call.start_byte < body.end_byte]
        for at, call in inside:
            waited = call.parent.type == "await_expression"
            sure = outside(call) == "asks" and (waited or chain(call)[-1].endswith("Sync"))
            if (sure or waited) and around(call) == loop and every_time(call, loop) and _is_same(call, loop, seen.variables):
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
        elif target and ASKS.match(name.rpartition(".")[2]) and (way := asks_through(db, target)):
            yield _hit(db, clue.loop, name, line, way)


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
        What `slow.asks_through` found. Empty when the call itself reaches outside.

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
