"""What the rules about loops over a list have in common."""

from ..facts.modules import names_in
from ..facts.syntax import field, text, unwrapped
from ..facts.variables import FUNCTIONS

LOOPS = {"for_statement", "for_in_statement", "while_statement", "do_statement"}
"""Loops as the syntax tree names them."""

VIEWS = {"entries", "keys", "values"}
"""What a list can give to go over it that still reads the list itself."""

BRANCHES = {"if_statement", "ternary_expression", "switch_statement", "catch_clause", "binary_expression"}
"""Code that only some turns run a part of."""


def list_body(loop):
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


def around(node):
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


def every_time(call, loop):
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


def gone_over(loop):
    """
    Find the list that a loop goes over from the front.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    tuple of (tree_sitter.Node or None, list of tree_sitter.Node, bool)
        The list, the names each turn gives a value to, and whether it goes by a counter. No list when it goes over
        something else, such as a copy, and when a counter goes down.
    """
    nothing = None, [], False
    if loop.type == "for_in_statement":
        if not any(child.type == "of" for child in loop.children):
            return nothing
        over, left = unwrapped(loop.child_by_field_name("right")), loop.child_by_field_name("left")
        if over.type == "call_expression":  # rows.entries()
            called = unwrapped(over.child_by_field_name("function"))
            given = over.child_by_field_name("arguments").named_children  # Object.entries(rows) makes a new list
            if called.type != "member_expression" or field(called, "property") not in VIEWS or given:
                return nothing
            over = unwrapped(called.child_by_field_name("object"))
        return (over, _names(left), False) if over.type in ("identifier", "member_expression") else nothing
    if loop.type != "for_statement":
        return nothing
    step, condition = loop.child_by_field_name("increment"), _inner(loop.child_by_field_name("condition"))
    if step is None or condition is None or condition.type != "binary_expression":
        return nothing
    counter = _counts_up(step)
    end = unwrapped(condition.child_by_field_name("right"))
    small = unwrapped(condition.child_by_field_name("left"))
    if counter is None or text(small) != text(counter) or condition.child_by_field_name("operator").type != "<":
        return nothing
    if end.type != "member_expression" or field(end, "property") != "length":
        return nothing
    return unwrapped(end.child_by_field_name("object")), [counter], True


def _counts_up(step):
    """
    Find the counter that the last part of a ``for`` moves one up.

    Parameters
    ----------
    step : tree_sitter.Node
        That part.

    Returns
    -------
    tree_sitter.Node or None
        The counter's name. None when it does anything else.
    """
    if step.type == "update_expression" and step.child_by_field_name("operator").type == "++":
        counter = step.child_by_field_name("argument")
    elif step.type == "augmented_assignment_expression" and text(step.child_by_field_name("right")) == "1":
        counter = step.child_by_field_name("left") if step.child_by_field_name("operator").type == "+=" else None
    else:
        counter = None
    return counter if counter is not None and counter.type == "identifier" else None


def _inner(node):
    """
    Look through the statement that the grammar puts around a ``for``'s condition.

    Parameters
    ----------
    node : tree_sitter.Node or None
        The condition.

    Returns
    -------
    tree_sitter.Node or None
        The value in it.
    """
    if node is not None and node.type == "expression_statement" and node.named_children:
        node = node.named_children[0]
    return unwrapped(node)


def _names(pattern):
    """
    Find the places in a pattern that name a variable.

    Parameters
    ----------
    pattern : tree_sitter.Node
        A name, or a pattern that takes a value apart.

    Returns
    -------
    list of tree_sitter.Node
        The places.
    """
    named, waiting, found = set(names_in(pattern)), [pattern], []
    while waiting:
        node = waiting.pop()
        if node.type in ("identifier", "shorthand_property_identifier_pattern") and text(node) in named:
            found.append(node)
        waiting.extend(node.named_children)
    return found


def root_name(node):
    """
    Find the variable that a dotted name starts at.

    Parameters
    ----------
    node : tree_sitter.Node
        The name, such as ``this.rows`` or ``rows``.

    Returns
    -------
    tree_sitter.Node
        Its first part.
    """
    while node.type == "member_expression":
        node = unwrapped(node.child_by_field_name("object"))
    return node
