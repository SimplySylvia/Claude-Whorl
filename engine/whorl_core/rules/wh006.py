"""WH006: a loop over a list that goes through the whole list again for each item."""

from ..facts.seen import Clue
from ..facts.syntax import dotted, field, text, unwrapped
from ..facts.variables import FUNCTIONS, within
from ..layout.loop import draw_loop
from .boxes import box_at
from .clues import clues
from .lists import gone_over, root_name
from .rule import Hit, Rule

GOES_THROUGH = {"every", "filter", "find", "findIndex", "findLast", "flatMap", "forEach", "includes", "indexOf", "map", "reduce", "some"}
"""What a list can do that goes through it from the start."""


def _look(seen):
    """
    Find loops that go through their own list again.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each outer loop, with the list's name. Its lines are where the list is gone through again.
    """
    for function, number, loop in seen.loops:
        over = gone_over(loop)[0]
        if over is None or "?" in dotted(over) or text(over).isupper():  # KINDS is a short list written in the code
            continue
        inner = [other for home, _, other in seen.loops if home == function and other != loop and _is_whole(other)]
        places = [(node, gone_over(node)[0]) for node in inner]
        places += [(call, _list_of(call)) for _, call in seen.calls.get(function, ()) if call.type == "call_expression"]
        lines = [
            node.start_point.row + 1
            for node, again in places
            if again is not None and _in_body(node, loop) and dotted(again) == dotted(over)
            and seen.variables.same(root_name(again), root_name(over))
        ]
        if lines and seen.variables.same_every_turn(root_name(over), loop, inside=False):
            yield Clue(function, number, {"list": dotted(over)}, sorted(set(lines)))


def _in_body(node, loop):
    """
    Tell whether some code is in the body of a loop, and runs there and not later.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    bool
        Whether it is. The head doesn't count, as it may only run once.
    """
    if not within(node, loop.child_by_field_name("body")):
        return False
    while node != loop:
        if node.type in FUNCTIONS:
            return False
        node = node.parent
    return True


def _is_whole(loop):
    """
    Tell whether a loop starts at the first item.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    bool
        False for ``for (let j = i + 1; …)``, which compares each pair once. That is often the only way.
    """
    start = field(loop, "initializer")
    return start is None or start.rstrip("; ").endswith("= 0")


def _list_of(call):
    """
    Find the list that a call goes through.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    tree_sitter.Node or None
        ``rows`` for ``rows.find(…)``. None when the call does something else.
    """
    called = unwrapped(call.child_by_field_name("function"))
    if called is None or called.type != "member_expression" or field(called, "property") not in GOES_THROUGH:
        return None
    return unwrapped(called.child_by_field_name("object"))


def _hits(db):
    """
    Show each loop with the places that go through its list again.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each outer loop.
    """
    for clue in clues(db, "WH006"):
        picture = draw_loop(db, clue.loop)
        head, name = picture["nodes"][1], clue.data["list"]
        path, marks = [(head["id"], f"{head['label']}: goes through {name}")], []
        for line in clue.lines:
            path.append((box_at(picture, line)["id"], f"L{line} goes through {name} again"))
            marks.append({"line": line, "kind": "cause", "step": len(path), "note": f"all of {name}, for each item"})
        marks.append({"line": head["lines"][0], "kind": "effect", "step": 1})
        why = [f"The loop goes through {name}, and so does L{line} in every turn." for line in clue.lines]
        yield Hit(picture, path, [*why, "Twice the items take four times the work."], marks)


RULE = Rule(
    "WH006",
    "Nested loop over the same list",
    "low",
    (
        "The list may never have more than a few items.",
        "Comparing every item with every other one may be the point.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
