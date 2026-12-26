"""Find Python loops that change the list, set or dict they go over, for WH003."""

from ...facts.python.syntax import dotted
from ...facts.seen import Clue
from ...facts.syntax import text
from .tree import LEAVES, LOOPS, given_in, holds, inside

MOVES = {"remove", "pop", "insert", "sort", "reverse", "discard", "popitem"}
"""What takes away or moves what is still to come. ``append`` adds to the end, and is often meant."""

LIVE = {"items", "keys", "values"}
"""What gives the parts of a dict and not a copy of them, so that a change to the dict stops the loop with an error."""


def look(seen):
    """
    Find loops that change what they go over.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each, with its ``changes``: ``call``, the number of the call, or ``code`` for a ``del``. The lines are those of the
        changes.
    """
    for function, number, loop in seen.loops:
        name = _gone_over(loop) if loop.type == "for_statement" else ""
        if not name:
            continue
        found = []
        for at, call in seen.calls.get(function, ()):
            what = call.child_by_field_name("function")
            if what.type == "attribute" and text(what.child_by_field_name("attribute")) in MOVES and holds(loop, call):
                if dotted(what.child_by_field_name("object")) == name:
                    found.append((call, {"call": at, "sure": True}))
        for part in inside(loop.child_by_field_name("body")):
            if part.type == "delete_statement":
                gone = [one for one in part.named_children if one.type == "subscript" and dotted(one.child_by_field_name("value")) == name]
                found += [(part, {"code": f"del {text(one)}", "sure": True}) for one in gone]
        body = loop.child_by_field_name("body")
        kept = [(part, change) for part, change in found if holds(body, part) and not _ends_after(part, loop)]
        if kept and name not in [given for given, _ in given_in(body)]:
            kept.sort(key=lambda one: one[0].start_byte)
            yield Clue(function, number, {"changes": [change for _, change in kept]}, [part.start_point.row + 1 for part, _ in kept])


def _gone_over(loop):
    """
    Name the list, set or dict itself that a ``for`` goes over.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    str
        For example ``this.rows`` for ``enumerate(self.rows)`` in a method that names its object something else, and mostly as it is
        written. Empty for a copy, such as ``list(rows)``, and for anything with no name.
    """
    node = loop.child_by_field_name("right")
    if node.type == "call":
        what, handed = node.child_by_field_name("function"), node.child_by_field_name("arguments").named_children
        if text(what) == "enumerate" and handed:
            node = handed[0]
        elif what.type == "attribute" and text(what.child_by_field_name("attribute")) in LIVE and not handed:
            node = what.child_by_field_name("object")
    name = dotted(node) if node.type in ("identifier", "attribute") else ""
    return "" if "?" in name else name


def _ends_after(node, loop):
    """
    Tell whether a loop always ends once some code in it is done.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    bool
        Whether a ``break``, ``return`` or ``raise`` follows it, with no ``continue`` in between.
    """
    while node != loop:
        if node.type in LEAVES:
            return True
        after = node.next_named_sibling if node.parent.type == "block" else None
        while after is not None:
            if any(part.type == "continue_statement" for part in inside(after)):
                return False
            if after.type in LEAVES or (after.type == "break_statement" and _broken_by(after) == loop):
                return True
            after = after.next_named_sibling
        node = node.parent
    return False


def _broken_by(node):
    """
    Find the loop that a ``break`` ends.

    Parameters
    ----------
    node : tree_sitter.Node
        The ``break``.

    Returns
    -------
    tree_sitter.Node
        The loop.
    """
    while node.type not in LOOPS:
        node = node.parent
    return node
