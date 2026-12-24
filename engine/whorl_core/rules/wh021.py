"""WH021: a loop that asks for page after page, and would go round for ever if the answer named the same page again."""

import re

from ..facts.seen import Clue
from ..facts.syntax import is_awaited, text, unwrapped
from ..facts.variables import within
from ..layout.loop import draw_loop
from .boxes import box_at
from .clues import clues
from .limits import find, is_capped
from .rule import Hit, Rule
from .slow import chain

NEXT = re.compile(r"cursor|token|next|continuation|marker", re.I)
"""Words in the name of what an answer says about the next page."""

FIELD = re.compile(r"^[\w.?!\[\]]+\.\w+!?$|^\w*(cursor|token|page)\w*$", re.I)
"""A part of an answer, or a name for it. The last row's id isn't one: rows are in order, so that moves on by itself."""

NOTHING = re.compile(r"^(null|undefined|''|\"\"|``|true|false|\d+)$")
"""What a cursor is compared with to see whether there is one."""


SCANS = re.compile(r"^([hsz]?scan|s?scanStream)$", re.I)
"""Names of calls to Redis, whose cursor always comes back to 0."""


def _look(seen):
    """
    Find loops whose next request depends on what the last answer said.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each loop that nothing else ends: the name of the cursor. Its lines are those of the request and of the
        place where the cursor changes.
    """
    for function, number, loop in seen.loops:
        if loop.type == "for_in_statement" or not NEXT.search(text(loop)) or is_capped(loop, seen.variables):
            continue
        asks = [call for _, call in seen.calls.get(function, ()) if within(call, loop) and is_awaited(call)]
        for change in find(loop.child_by_field_name("body"), {"assignment_expression"}):
            cursor, value = change.child_by_field_name("left"), _plain(change.child_by_field_name("right"))
            if cursor.type != "identifier" or not _names_next(value, text(cursor)):
                continue
            ask = next((call for call in asks if _uses(call, cursor, loop, seen.variables)), None)
            if ask is not None and not SCANS.match(chain(ask)[-1]) and not _is_compared(loop, cursor, value):
                yield Clue(function, number, {"cursor": text(cursor)}, [ask.start_point.row + 1, change.start_point.row + 1])
                break


def _names_next(value, cursor):
    """
    Tell whether a value is what an answer says about the next page.

    Parameters
    ----------
    value : str
        The code of the value.
    cursor : str
        The name of what it is given to.

    Returns
    -------
    bool
        True for ``page.nextCursor``, and for ``page = await list({ after: page.next })``, where the answer itself is kept.
    """
    if value.startswith("await "):
        return re.search(rf"\b{re.escape(cursor)}\??\.\w*({NEXT.pattern})", value, re.I) is not None
    return FIELD.match(value) is not None and NEXT.search(value) is not None


def _plain(value):
    """
    Get the code of a value without what stands in for it when it is empty.

    Parameters
    ----------
    value : tree_sitter.Node
        The value.

    Returns
    -------
    str
        For ``page.next ?? undefined``, it is ``page.next``.
    """
    value = unwrapped(value)
    if value.type == "binary_expression" and text(value.child_by_field_name("operator")) in ("??", "||"):
        return _plain(value.child_by_field_name("left"))
    return text(value)


def _uses(call, cursor, loop, variables):
    """
    Tell whether a call is given a cursor, also through a value made in the loop.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.
    cursor : tree_sitter.Node
        The name of the cursor.
    loop : tree_sitter.Node
        The loop.
    variables : variables.Variables
        The variables of the file.

    Returns
    -------
    bool
        Whether it is.
    """
    kinds = {"identifier", "shorthand_property_identifier"}
    given = {text(name) for name in find(call, kinds)}
    if text(cursor) in given:
        return True
    for line in find(loop.child_by_field_name("body"), {"variable_declarator", "call_expression"}):
        if text(cursor) in {text(name) for name in find(line, kinds)} and not within(call, line):
            first = line.child_by_field_name("name") or line.child_by_field_name("function")
            if first is not None and given & {text(name) for name in find(first, {"identifier"})}:
                return True
    return False


def _is_compared(loop, cursor, value):
    """
    Tell whether a loop looks if the next cursor is a new one.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.
    cursor : tree_sitter.Node
        The name of the cursor.
    value : str
        The code of its next value.

    Returns
    -------
    bool
        True for ``next === cursor``, ``seen.has(next)`` and ``checkMoved(cursor, next)``.
    """
    names, body = {text(cursor), value}, loop.child_by_field_name("body")
    for call in find(body, {"call_expression"}):
        if names <= {text(part) for part in call.child_by_field_name("arguments").named_children}:
            return True
    for test in find(body, {"binary_expression"}):
        sides = [text(test.child_by_field_name(side)) for side in ("left", "right")]
        equal = text(test.child_by_field_name("operator")) in ("===", "!==", "==", "!=")
        if equal and names & set(sides) and not any(NOTHING.match(side) for side in sides):
            return True
    return any(re.search(rf"\.(has|includes)\({re.escape(name)}\)", text(loop)) for name in names)


def _hits(db):
    """
    Show each loop.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each.
    """
    for clue in clues(db, "WH021"):
        ask, change = clue.lines
        cursor, picture = clue.data["cursor"], draw_loop(db, clue.loop)
        head = picture["nodes"][1]["id"]
        path = [(box_at(picture, ask)["id"], f"asks for a page with {cursor}")]
        path.append((box_at(picture, change)["id"], f"takes the next {cursor} from the answer"))
        path.append((head, "asks again, also when it is the same one"))
        marks = [{"line": change, "kind": "cause", "step": 2, "note": f"nothing checks that {cursor} is a new one"}]
        marks.append({"line": ask, "kind": "effect", "step": 1, "note": "may ask for the same page again"})
        why = [f"What is asked for on L{ask} comes from the last answer (L{change})."]
        why.append("Nothing compares it with the one before, and nothing counts the pages or looks at the clock.")
        yield Hit(picture, path, why, marks)


RULE = Rule(
    "WH021",
    "Pagination that trusts the answer to end it",
    "low",
    (
        "The service may promise that each answer names a new page. Most do.",
        "What it calls may check that itself.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
