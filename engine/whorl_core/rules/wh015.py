"""WH015: a loop that sends one query or request for each item of a list."""

import re

from ..facts.seen import Clue
from ..facts.syntax import field, is_awaited, text, unwrapped
from ..facts.variables import FUNCTIONS, within
from ..layout.loop import draw_loop
from .boxes import box_at
from .clues import clues
from .lists import around, list_body
from .python import asks
from .rule import Hit, Rule
from .slow import ASKS, FILE_READS, asks_through, chain, outside

PARTS = re.compile(r"batch|chunk|page|slice|part", re.I)
"""Names of a group of items. A query for each group is what helps."""

MANY_AT_ONCE = re.compile(r"\bin:|\binArray\(|\bANY\(|\bIN \(|\bmget\b|Many\(ids|ByIds\b", re.I)
"""What a query looks like that already asks for many items."""


def _look(seen):
    """
    Find calls in a loop over a list that ask for something about the item.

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
        if body is None or _is_short(loop) or _stops_early(body):
            continue
        for at, call in seen.calls.get(function, ()):
            if not body.start_byte <= call.start_byte < body.end_byte or around(call) != loop or not is_awaited(call):
                continue
            what = outside(call)
            if what == "tells" or MANY_AT_ONCE.search(text(call)) or FILE_READS.match(chain(call)[-1]):
                continue
            if _is_about_item(call, loop, seen.variables):
                yield Clue(function, number, {"call": at, "sure": what == "asks"}, [call.start_point.row + 1])


def _is_short(loop):
    """
    Tell whether a loop goes over a few things that are written in the code, or over groups of items.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    bool
        Whether it does: ``["day", "week"]``, ``KINDS``, ``chunk(rows, 50)``, or steps of more than one.
    """
    if loop.type == "for_statement":
        return not re.search(r"\+\+|\+= 1\b", field(loop, "increment") or "")
    over = unwrapped(loop.child_by_field_name("right"))
    if over.type == "array" or (over.type == "identifier" and text(over).isupper()):
        return True
    return bool(PARTS.search(text(over)) or PARTS.search(field(loop, "left")))


def _stops_early(body):
    """
    Tell whether a loop looks for one item and stops when it has it.

    Parameters
    ----------
    body : tree_sitter.Node
        The loop's body.

    Returns
    -------
    bool
        Whether a ``break`` or a ``return`` is in it.
    """
    waiting = [body]
    while waiting:
        node = waiting.pop()
        if node.type in ("break_statement", "return_statement"):
            return True
        if node.type not in FUNCTIONS and node.type != "switch_statement":
            waiting.extend(node.named_children)
    return False


def _is_about_item(call, loop, variables):
    """
    Tell whether what a call asks for rests on the item, and on nothing that an earlier turn found.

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
        False when the next question needs the last answer, since those can't be asked together.
    """
    about, waiting = False, [call]
    while waiting:
        node = waiting.pop()
        waiting.extend(node.named_children)
        if node.type in ("identifier", "shorthand_property_identifier") and node.start_byte != call.start_byte:
            made_here = variables.made_within(node, loop)
            if not made_here and any(within(place, loop) for place in variables.written(node)):
                return False
            about = about or made_here
    return about


def _hits(db):
    """
    Find the calls that reach outside the program, also through functions of the repo.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each call.
    """
    for clue in clues(db, "WH015"):
        row = "SELECT name, line, to_node FROM calls WHERE caller = ? AND number = ?"
        name, line, target = db.execute(row, (clue.node, clue.data["call"])).fetchone()
        if clue.data["sure"]:
            yield _hit(db, clue.loop, name, line, [])
        elif target and ASKS.match(name.rpartition(".")[2]) and (way := asks_through(db, target)):
            if FILE_READS.match(way[-1].split(" ")[0].rpartition(".")[2]):
                continue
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
    head, note = picture["nodes"][1], "waits for one answer per item"
    path = [(head["id"], f"{head['label']}: goes through a list"), (box_at(picture, line)["id"], f"{name}: {note}")]
    why = [f"{name} (L{line}) asks about the item of this turn, and the next turn waits for it."]
    if way:
        why.append(f"It leads to {', then '.join(way)}.")
    marks = [{"line": line, "kind": "cause", "step": 2, "note": note}]
    marks.append({"line": head["lines"][0], "kind": "effect", "step": 1})
    return Hit(picture, path, why, marks, "med" if way else "high")


RULE = Rule(
    "WH015",
    "One query or request per item in a loop",
    "med",
    (
        "The list may never have more than a few items.",
        "What it asks may have no way to ask for many at once, or a limit on how many requests it takes.",
    ),
    _hits,
    look=_look,
    look_python=asks.look,
)
"""The rule."""
