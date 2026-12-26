"""Find a Python ``except`` in a loop that keeps a failure to itself, for WH007."""

import re

from ...facts.python.syntax import dotted
from ...facts.seen import Clue
from ...facts.syntax import text
from ...join.loops import TRIES, WAIT
from .tree import FUNCTIONS, LOOPS, called_in, inside, is_text, over

TELLS_NOBODY = {"comment", "pass_statement", "continue_statement"}
"""What can be in an ``except`` and leaves no trace of the failure."""

SAYS_SOMETHING = {"raise_statement", "if_statement", "call", "match_statement", "try_statement", "assert_statement", "yield"}
"""What after the loop may tell that every try failed."""

NOT_YET = re.compile(
    r"Empty|Timeout|TimedOut|BlockingIO|WouldBlock|Interrupted|StopIteration|StopAsyncIteration"
    r"|DoesNotExist|NotFound|NoSuch"
)
"""Errors that say that something isn't there yet. A loop that catches those waits for it, and nothing failed."""


def look(seen):
    """
    Find an ``except`` in a loop that keeps quiet, and say whether the code after the loop does too.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        As those of WH007 for TypeScript. A ``for`` over things that differ isn't looked at: it tries another one, not the same again.
    """
    for function, number, loop in seen.loops:
        if loop.type == "for_statement" and not over(loop).startswith("range(") and not TRIES.search(over(loop)):
            continue
        for part in inside(loop.child_by_field_name("body"), (*FUNCTIONS, *LOOPS)):
            if part.type != "except_clause":
                continue
            body = part.named_children[-1]
            caught = " ".join(text(one) for one in part.named_children[:-1])
            if body.type != "block" or NOT_YET.search(caught) or not all(map(_is_quiet, body.named_children)):
                continue
            if not _goes_round(part, loop):
                continue
            said = any(one.type == "comment" for one in inside(part))
            yield Clue(function, number, {"comment": said, "told": _is_told_after(loop)}, [part.start_point.row + 1])


def _is_quiet(node):
    """
    Tell whether a statement in an ``except`` leaves no trace of the failure.

    Parameters
    ----------
    node : tree_sitter.Node
        The statement.

    Returns
    -------
    bool
        True for ``pass``, ``continue``, ``tries += 1`` and ``time.sleep(1)``.
    """
    if node.type in TELLS_NOBODY or is_text(node):
        return True
    call = called_in(node)
    if call is not None:
        return WAIT.search(dotted(call.child_by_field_name("function")).rpartition(".")[2]) is not None
    return node.type == "expression_statement" and node.named_children[0].type == "augmented_assignment"


def _goes_round(clause, loop):
    """
    Tell whether nothing but the next turn follows an ``except``.

    Parameters
    ----------
    clause : tree_sitter.Node
        The ``except``.
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    bool
        False when the turn goes on with other work, so that the failure was of something it can do without.
    """
    if any(part.type == "continue_statement" for part in clause.named_children[-1].named_children):
        return True
    node = clause.parent
    while node != loop:
        after = node.next_named_sibling if node.parent.type == "block" else None
        while after is not None:
            if not _is_quiet(after):
                return False
            after = after.next_named_sibling
        node = node.parent
    return True


def _is_told_after(loop):
    """
    Tell whether the code after a loop may tell that every try failed.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    bool
        Whether its ``else``, or what follows it, raises, decides or calls something, or gives something back.
    """
    node, follows = loop, [loop.child_by_field_name("alternative")]
    while node is not None and node.type not in FUNCTIONS:
        after = node.next_named_sibling
        while after is not None:
            follows.append(after)
            after = after.next_named_sibling
        node = node.parent
    for part in (one for start in follows if start is not None for one in inside(start)):
        if part.type in SAYS_SOMETHING or (part.type == "return_statement" and part.named_children):
            return True
    return False
