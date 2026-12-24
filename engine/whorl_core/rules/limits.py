"""What the rules about loops that ask again have in common: what decides whether a loop goes on, and whether that ends."""

import re

from ..facts.syntax import text
from ..facts.variables import FUNCTIONS, within
from .lists import LOOPS

CLOCK = re.compile(r"\bnow\(\)|Date\.now\(|performance\.now\(|hrtime|deadline|aborted|new Date\(", re.I)
"""Words in a condition that ends something after some time, or when somebody stops it."""

LEAVES = {"return_statement", "throw_statement", "break_statement"}
"""What ends a loop from inside."""


def is_capped(loop, variables):
    """
    Tell whether something ends a loop after a number of turns, or after some time.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.
    variables : variables.Variables
        The variables of the file.

    Returns
    -------
    bool
        Whether what decides if it goes on reads a counter or the clock.
    """
    if any(CLOCK.search(code) for code in asked(loop)) or _is_full(loop, variables):
        return True
    names = [name for condition in _conditions(loop) for name in find(condition, {"identifier"})]
    return any(within(place, loop) and _counts(place) for name in names for place in _changes(name, loop, variables))


def _is_full(loop, variables):
    """
    Tell whether a loop ends when a list that it fills is long enough.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.
    variables : variables.Variables
        The variables of the file.

    Returns
    -------
    bool
        True for ``while (pages.length < 10)`` with a ``pages.push(…)`` in the loop.
    """
    for condition in _conditions(loop):
        for name in find(condition, {"identifier"}):
            long = re.search(rf"\b{re.escape(text(name))}\.(length|size)\b[^&|]*[<>]", text(condition))
            if long and not variables.made_within(name, loop) and f"{text(name)}.push(" in text(loop):
                return True
    return False


def asked(loop):
    """
    List the code of what decides whether a loop goes on.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    list of str
        The code of each condition, and of the values made in the loop that it reads.
    """
    made = {}
    for line in find(loop.child_by_field_name("body"), {"variable_declarator"}):
        if line.child_by_field_name("value") is not None:
            made[text(line.child_by_field_name("name"))] = text(line.child_by_field_name("value"))
    code = []
    for condition in _conditions(loop):
        code.append(text(condition))
        code += [made[text(name)] for name in find(condition, {"identifier"}) if text(name) in made]
    return code


def _conditions(loop):
    """
    List what decides whether a loop goes on.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    list of tree_sitter.Node
        Its own condition, and that of each ``if`` that leads out of it or to the next turn.
    """
    head = loop.child_by_field_name("condition")
    tests = [] if head is None else [head]
    for branch in find(loop.child_by_field_name("body"), {"if_statement"}):
        if find(branch, {*LEAVES, "continue_statement"}):
            tests.append(branch.child_by_field_name("condition"))
    return tests


def _changes(name, loop, variables):
    """
    List where a variable gets another value, also in the last part of a ``for``.

    Parameters
    ----------
    name : tree_sitter.Node
        A place with its name.
    loop : tree_sitter.Node
        The loop.
    variables : variables.Variables
        The variables of the file.

    Returns
    -------
    list of tree_sitter.Node
        Its name in each. For a value that is made in the loop, the places where what it is made of gets another value.
    """
    places = variables.written(name)
    made = variables.made_within(name, loop.child_by_field_name("body"))
    if made:  # const last = attempt === max
        for line in find(loop.child_by_field_name("body"), {"variable_declarator"}):
            value = line.child_by_field_name("value")
            if value is not None and text(line.child_by_field_name("name")) == text(name):
                places += [place for part in find(value, {"identifier"}) for place in variables.written(part)]
    return places


def _counts(place):
    """
    Tell whether a variable is counted up or down in a place.

    Parameters
    ----------
    place : tree_sitter.Node
        Its name there.

    Returns
    -------
    bool
        True for ``n++``, ``n -= 1`` and ``n = n + 1``.
    """
    parent = place.parent
    if parent.type in ("update_expression", "augmented_assignment_expression"):
        return True
    grows = rf"=\s*{re.escape(text(place))}\s*[-+*]"
    return parent.type == "assignment_expression" and re.search(grows, text(parent)) is not None


def find(node, kinds):
    """
    Find the nodes of some kinds in a loop's body, leaving out the loops and functions inside it.

    Parameters
    ----------
    node : tree_sitter.Node
        Where to look.
    kinds : set of str
        The kinds.

    Returns
    -------
    list of tree_sitter.Node
        In the order of the code.
    """
    found, waiting = [], [node]
    while waiting:
        node = waiting.pop()
        if node.type in kinds:
            found.append(node)
        if node.type not in FUNCTIONS and node.type not in LOOPS:
            waiting.extend(reversed(node.named_children))
    return found


def function_around(node):
    """
    Get the code of the function that some code is in.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    tree_sitter.Node
        The function, or the whole file.
    """
    while node.parent is not None and node.type not in FUNCTIONS:
        node = node.parent
    return node
