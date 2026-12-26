"""WH007: a loop that tries again after a failure, and never says that anything failed."""

import re

from ..facts.seen import Clue
from ..facts.syntax import text
from ..facts.variables import FUNCTIONS
from ..join.loops import WAIT
from ..layout.loop import draw_loop
from .boxes import box_at
from .clues import clues
from .lists import LOOPS
from .python import quiet
from .rule import Hit, Rule
from .slow import chain

TELLS_NOBODY = {"comment", "empty_statement", "continue_statement", "statement_block"}
"""What can be in a ``catch`` and leaves no trace of the failure."""

SAYS_SOMETHING = {"throw_statement", "if_statement", "call_expression", "switch_statement", "try_statement"}
"""What after the loop may tell that every try failed."""


def _look(seen):
    """
    Find a ``catch`` in a loop that keeps quiet, where the code after the loop keeps quiet too.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each, with whether a comment is in it and whether anything after the loop could tell.
    """
    for function, number, loop in seen.loops:
        waiting = [loop.child_by_field_name("body")]
        while waiting:
            node = waiting.pop()
            if node.type in FUNCTIONS or node.type in LOOPS:
                continue
            if node.type == "catch_clause":
                body = node.child_by_field_name("body")
                if all(_is_quiet(part) for part in body.named_children):
                    said = any(part.type == "comment" for part in body.named_children)
                    yield Clue(function, number, {"comment": said, "told": _is_told_after(loop)}, [node.start_point.row + 1])
            waiting.extend(reversed(node.named_children))


def _is_quiet(node):
    """
    Tell whether a statement in a ``catch`` leaves no trace of the failure.

    Parameters
    ----------
    node : tree_sitter.Node
        The statement.

    Returns
    -------
    bool
        True for a comment, ``continue``, ``tries++`` and ``await sleep(100)``.
    """
    if node.type != "expression_statement" or not node.named_children:
        return node.type in TELLS_NOBODY
    does = node.named_children[0]
    if does.type == "await_expression":
        does = does.named_children[0]
        if does.type == "new_expression":  # new Promise((done) => setTimeout(done, 100))
            return re.search(r"\bsetTimeout\(", text(does)) is not None
        return does.type == "call_expression" and WAIT.search(chain(does)[-1]) is not None
    return does.type in ("update_expression", "augmented_assignment_expression")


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
        Whether it throws, decides or calls something, or gives something back.
    """
    node = loop
    while node is not None and node.type not in FUNCTIONS:
        after = node.next_named_sibling
        while after is not None:
            waiting = [after]
            while waiting:
                part = waiting.pop()
                if part.type in SAYS_SOMETHING or (part.type == "return_statement" and part.named_children):
                    return True
                waiting.extend(part.named_children)
            after = after.next_named_sibling
        node = node.parent
    return False


def _hits(db):
    """
    Keep those in a loop that tries again.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each ``catch``.
    """
    for clue in clues(db, "WH007"):
        [kind] = db.execute("SELECT kind FROM loops WHERE id = ?", (clue.loop,)).fetchone()
        if kind != "retry" or clue.data["told"]:
            continue
        picture = draw_loop(db, clue.loop)
        head, line = picture["nodes"][1], clue.lines[0]
        [file] = db.execute("SELECT file FROM nodes WHERE id = ?", (clue.node,)).fetchone()
        word = "except" if file.endswith(".py") else "catch"
        note = "nothing is thrown, logged or kept"
        path = [(head["id"], f"{head['label']}: tries again"), (box_at(picture, line)["id"], f"{word}: {note}")]
        marks = [{"line": line, "kind": "cause", "step": 2, "note": note}]
        marks.append({"line": head["lines"][0], "kind": "effect", "step": 1})
        sure = "low" if clue.data["comment"] else "high"  # somebody thought about it
        why = [f"The {word} on L{line} leaves no trace of the failure.", "Nothing after the loop tells that every try failed."]
        yield Hit(picture, path, why, marks, sure)


RULE = Rule(
    "WH007",
    "Swallowed error in a retry loop",
    "high",
    (
        "What it does may not matter enough to tell anybody, as with statistics.",
        "The function it calls may log the failure itself.",
    ),
    _hits,
    look=_look,
    look_python=quiet.look,
)
"""The rule."""
