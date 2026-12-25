"""What the rules about loops over a list have in common."""

from ..facts.syntax import field
from ..facts.variables import FUNCTIONS

LOOPS = {"for_statement", "for_in_statement", "while_statement", "do_statement"}
"""Loops as the syntax tree names them."""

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
