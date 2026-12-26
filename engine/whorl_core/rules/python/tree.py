"""Small questions about a Python loop that several rules ask."""

from ...facts.python.syntax import names_in
from ...facts.syntax import text

FUNCTIONS = ("function_definition", "lambda")

LOOPS = ("for_statement", "while_statement")

LEAVES = ("return_statement", "raise_statement")
"""What always ends a loop that it is in."""

GIVES = {"assignment": "left", "augmented_assignment": "left", "for_statement": "left", "named_expression": "name", "as_pattern": "alias"}
"""Code that gives a value to a name of the function, with the part where the name is."""


def inside(node, apart=FUNCTIONS):
    """
    Go through the code in a node.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.
    apart : tuple of str, optional
        The kinds of code to leave out, with everything in them.

    Yields
    ------
    tree_sitter.Node
        Each part, in code order, first the node itself.
    """
    waiting = [node]
    while waiting:
        node = waiting.pop()
        yield node
        waiting.extend(part for part in reversed(node.named_children) if part.type not in apart)


def holds(outer, node):
    """
    Tell whether some code is in other code.

    Parameters
    ----------
    outer, node : tree_sitter.Node
        The code around it, and the code.

    Returns
    -------
    bool
        Whether it is.
    """
    return outer.start_byte <= node.start_byte and node.end_byte <= outer.end_byte


def around(node, kinds):
    """
    Find the nearest code of some kind around a node.

    Parameters
    ----------
    node : tree_sitter.Node
        The node.
    kinds : tuple of str
        The kinds.

    Returns
    -------
    tree_sitter.Node
        The code. The top of the file when there is none.
    """
    while node.parent is not None and node.parent.type not in kinds:
        node = node.parent
    return node.parent or node


def given_in(node):
    """
    List the names that code gives a value to.

    Parameters
    ----------
    node : tree_sitter.Node
        The code. Functions inside it have their own names.

    Returns
    -------
    list of tuple of (str, tree_sitter.Node)
        Each name, with the code that does it.
    """
    found = []
    for part in inside(node):
        if part.type in GIVES:
            found += [(name, part) for name in names_in(part.child_by_field_name(GIVES[part.type]))]
    return found


def called_in(node):
    """
    Find the call that a statement is, with or without ``await``.

    Parameters
    ----------
    node : tree_sitter.Node
        The statement.

    Returns
    -------
    tree_sitter.Node or None
        None when it is something else.
    """
    does = node.named_children[0] if node.type == "expression_statement" and node.named_children else None
    if does is not None and does.type == "await" and does.named_children:
        does = does.named_children[0]
    return does if does is not None and does.type == "call" else None


def is_text(node):
    """
    Tell whether a statement is only a text or ``...``, which does nothing.

    Parameters
    ----------
    node : tree_sitter.Node
        The statement.

    Returns
    -------
    bool
        Whether it is.
    """
    return node.type == "expression_statement" and bool(node.named_children) and node.named_children[0].type in ("string", "ellipsis")


def over(loop):
    """
    Say what a ``for`` goes over.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    str
        The code after ``in``. Empty for a ``while``.
    """
    return text(loop.child_by_field_name("right")) if loop.type == "for_statement" else ""
