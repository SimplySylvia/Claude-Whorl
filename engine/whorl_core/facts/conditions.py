"""Tell whether anything can change what a loop's condition reads."""

from .syntax import WRAPPERS, text, unwrapped
from .variables import function_of, within

SAME_VALUE = {"===", "!==", "==", "!=", "&&", "||", "??", "!", "typeof"}
"""Operators whose answer about an object doesn't change when something inside the object does."""

BY_SIZE = {"<", "<=", ">", ">="}
"""Operators that compare by size. With a number on one side, the other side is taken to be a number too."""

LITERALS = {"number", "string", "true", "false", "null", "undefined"}
"""Values written out in the code."""



def fixed(loop, variables):
    """
    List what a loop's condition reads, if nothing can change it while the loop runs.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.
    variables : variables.Variables
        The variables of its file.

    Returns
    -------
    list of str
        The names, sorted. Empty when one of them may change, and when the condition reads anything but variables made in this
        file.
    """
    condition = None if loop.type == "for_in_statement" else loop.child_by_field_name("condition")
    read = _reads(condition)
    if not read or not all(_stays(node, beside, loop, variables) for node, beside in read):
        return []
    return sorted({text(node) for node, _ in read})


def _stays(node, beside, loop, variables):
    """
    Tell whether a variable stays the same while a loop runs.

    Parameters
    ----------
    node : tree_sitter.Node
        Where the loop's condition reads it.
    beside : tree_sitter.Node or None
        What it is compared with by size, when what is inside it matters. The variable itself when that can't be told.
    loop : tree_sitter.Node
        The loop.
    variables : variables.Variables
        The variables of its file.

    Returns
    -------
    bool
        Whether it does.
    """
    home = variables.home(node)
    if home is None:
        return False
    function = function_of(loop)
    # A variable of an outer function can also be changed by another call of the same function.
    outside = home != function
    if any(outside or within(place, loop) or function_of(place) != function for place in variables.written(node)):
        return False
    if beside is None or variables.is_plain(node) or variables.is_plain(beside):
        return True
    places = variables.handed_over(node)
    return not places or not (outside or any(function_of(place) == function for place in places))


def _reads(condition):
    """
    List the variables a condition reads.

    Parameters
    ----------
    condition : tree_sitter.Node or None
        The condition.

    Returns
    -------
    list of tuple of (tree_sitter.Node, tree_sitter.Node or None)
        Each place that reads one. With it, when the answer depends on what is inside the variable, as ``day < end`` does for
        two dates: what it is compared with, or the variable again if that can't be told. Empty when the condition holds a
        call, a field, an assignment or anything else that may change by itself.
    """
    found, waiting = [], [(condition, None)] if condition is not None else []
    while waiting:
        node, beside = waiting.pop()
        if node.type == "identifier":
            found.append((node, beside))
        elif node.type in WRAPPERS:
            waiting.append((unwrapped(node), beside))
        elif node.type == "expression_statement" and node.named_children:  # for (; a; )
            waiting.append((node.named_children[0], beside))
        elif node.type in ("binary_expression", "unary_expression", "ternary_expression"):
            operator = node.child_by_field_name("operator")
            parts = [child for child in node.named_children if child.type != "comment"]
            if beside is None and (operator is None or operator.type in SAME_VALUE):
                waiting.extend((part, None) for part in parts)
            elif operator is not None and operator.type in BY_SIZE:
                waiting.extend(zip(parts, reversed(parts)))
            else:
                waiting.extend((part, part) for part in parts)
        elif node.type not in LITERALS:
            return []
    return found
