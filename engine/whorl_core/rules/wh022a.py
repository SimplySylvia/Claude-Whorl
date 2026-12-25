"""WH022a: work that is started for each item of a list, and that nothing waits for."""

import re

from ..facts.seen import Clue
from ..facts.syntax import given, is_awaited, text, unwrapped
from ..facts.variables import FUNCTIONS, function_of, within
from .boxes import call_box, function_picture
from .clues import clues
from .effects import own_parts
from .lists import LOOPS, around
from .rule import Hit, Rule
from .slow import chain, outside

AT_ONCE = re.compile(
    r"^(push|unshift|pop|shift|splice|sort|reverse|fill|set|add|delete|clear|append\w*|log|debug|info|warn|error|trace|write|"
    r"forEach|assign|expect|it|test|describe|next|resolve|reject|emit|get|has|run|all|set[A-Z]\w*|addIssue|mock\w*|reset\w*|\w+Sync)$"
)
"""Names of calls that are over when they come back, so nothing has to wait for them."""


def _look(seen):
    """
    Find ``forEach(async …)``, and calls in a loop whose answer is dropped.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        For a ``forEach``, whether the function around it lets its caller wait, and whether the work catches its own errors.
        For another call, its number and whether it surely gives a promise. And one for each ``async`` function that catches
        its own errors: starting that one without waiting is a choice.
    """
    for function, node in seen.functions:
        if _is_async(node) and _catches(node):
            yield Clue(function, None, {"catches": True}, [node.start_point.row + 1])
        for at, call in seen.calls.get(function, ()):
            names, handed = chain(call), given(call)
            line = [call.start_point.row + 1]
            if names[-1] == "forEach" and handed:
                run = unwrapped(handed[0])
                if run.type in FUNCTIONS and text(run).startswith("async") and own_parts(run, {"await_expression"}):
                    yield Clue(function, None, {"each": True, "call": at, "sure": _is_async(node) and not _catches(run)}, line)
            elif call.parent.type == "expression_statement" and not AT_ONCE.match(names[-1]) and _in_loop(call):
                if not is_awaited(call) and not _is_handled(names, handed):
                    yield Clue(function, None, {"each": False, "call": at, "sure": outside(call) is not None}, line)


def _is_async(function):
    """
    Tell whether a function is ``async``.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.

    Returns
    -------
    bool
        Whether it is. The code outside all functions isn't, also in a file so broken that an ``async`` stands loose in it.
    """
    return function.type in FUNCTIONS and any(child.type == "async" for child in function.children)


def _catches(function):
    """
    Tell whether a function catches what goes wrong in all that it waits for.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.

    Returns
    -------
    bool
        Whether each ``await`` is in a ``try`` with a ``catch``. One that waits for nothing must give nothing back either.
    """
    tries = [part for part in own_parts(function, {"try_statement"}) if part.child_by_field_name("handler") is not None]
    safe = [part.child_by_field_name("body") for part in tries]
    waits = own_parts(function, {"await_expression"})
    if not waits:
        gives = [part for part in own_parts(function, {"return_statement"}) if part.named_children]
        return not gives and function.child_by_field_name("body").type == "statement_block"
    return all(any(within(wait, body) for body in safe) for wait in waits)


def _in_loop(call):
    """
    Tell whether a call is in a loop of its own function.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    bool
        Whether it is.
    """
    loop = around(call)
    return loop is not None and loop.type in LOOPS and function_of(loop) == function_of(call)


def _is_handled(names, handed):
    """
    Tell whether code says what happens when a promise fails.

    Parameters
    ----------
    names : list of str
        The names that lead to the call, from `slow.chain`.
    handed : list of tree_sitter.Node
        What it is given.

    Returns
    -------
    bool
        True for ``.catch(…)``, and for ``.then(…)`` with a second function.
    """
    return "catch" in names or (names[-1] == "then" and len(handed) > 1)


def _hits(db):
    """
    Show each call that gives a promise.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each. It is less sure when the function around a ``forEach`` can't be waited for either, or the work catches
        its own errors.
    """
    seen = list(clues(db, "WH022a"))
    safe = {clue.node for clue in seen if "catches" in clue.data}
    row = "SELECT c.name, c.to_node, n.async, n.name, n.file FROM calls c LEFT JOIN nodes n ON n.id = c.to_node"
    row += " WHERE c.caller = ? AND c.number = ?"
    for clue in seen:
        if "catches" in clue.data:
            continue
        [line], sure = clue.lines, clue.data["sure"]
        name, to, is_async, target, file = db.execute(row, (clue.node, clue.data["call"])).fetchone()
        if not clue.data["each"] and (to in safe or not (sure or is_async)):
            continue  # most calls end here, before the slow part, the drawing
        picture = function_picture(db, clue.node)
        box = call_box(picture, line)["id"]
        marks = [{"line": line, "kind": "cause", "step": 2, "note": "nothing waits for it"}]
        if clue.data["each"]:
            path = [(box, "starts work for each item"), (box, "goes on at once, as forEach doesn't wait")]
            why = [f"The function given to forEach on L{line} is async, and forEach drops what it gives back."]
            why.append("The code after it runs before the work is done.")
            yield Hit(picture, path, why, marks, "high" if sure else "low")
        else:
            path = [(box, f"starts {name} for each turn"), (box, "goes on at once, and drops the promise")]
            why = [f"{name} on L{line} gives back a promise, and nothing waits for it, keeps it or catches its error."]
            if is_async:
                why.append(f"{target} is async ({file}).")
            yield Hit(picture, path, why, marks, "high" if sure else "med")


RULE = Rule(
    "WH022a",
    "Work in a loop that nothing waits for",
    "high",
    (
        "It may be meant to run on by itself, and catch its own errors.",
        "What it calls may give back nothing to wait for, if only its name looks as if it does.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
