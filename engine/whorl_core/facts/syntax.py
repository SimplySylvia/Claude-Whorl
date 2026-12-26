"""Small questions about the syntax tree that tree-sitter builds from TypeScript."""

import hashlib

WRAPPERS = ("parenthesized_expression", "as_expression", "satisfies_expression", "non_null_expression", "type_assertion")
"""Syntax around a value that doesn't change which value it is."""


def text(node):
    """
    Get the code of a node.

    Parameters
    ----------
    node : tree_sitter.Node
        The node.

    Returns
    -------
    str
        The code as it is written.
    """
    return node.text.decode("utf-8", "replace")


def unquoted(node):
    """
    Get what a string says.

    Parameters
    ----------
    node : tree_sitter.Node
        A string in quotes.

    Returns
    -------
    str
        The text between them.
    """
    return text(node)[1:-1]


def field(node, name):
    """
    Get a named part of a node, as text.

    Parameters
    ----------
    node : tree_sitter.Node
        The node.
    name : str
        The part's name in the grammar.

    Returns
    -------
    str or None
        Its code, or None when the node has no such part.
    """
    part = node.child_by_field_name(name)
    return None if part is None else text(part)


def unwrapped(node):
    """
    Look through brackets and type casts at the value inside.

    Parameters
    ----------
    node : tree_sitter.Node or None
        A value.

    Returns
    -------
    tree_sitter.Node or None
        The innermost value.
    """
    while node is not None and node.type in WRAPPERS and node.named_children:
        node = node.named_children[-1 if node.type == "type_assertion" else 0]
    return node


def called(call):
    """
    Find what a call calls.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    tree_sitter.Node or None
        The part before the brackets. The grammar takes ``await load<Row>(id)`` for a call of ``await load``, and this gives ``load``.
    """
    node = call.child_by_field_name("function") or call.child_by_field_name("constructor")
    return node.named_children[0] if node is not None and node.type == "await_expression" else node


def given(call):
    """
    List what a call is given.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    list of tree_sitter.Node
        In order, without the comments between them.
    """
    handed = call.child_by_field_name("arguments")
    if handed is None or handed.type != "arguments":
        return []
    return [part for part in handed.named_children if part.type != "comment"]


WAITS_FOR_ALL = {"Promise.all", "Promise.allSettled"}
"""The calls that wait for each one in a list."""


def is_awaited(call):
    """
    Tell whether the code waits for what a call gives.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    bool
        Whether it does, also when the call has types, as in ``await load<Row>(id)``, or is one of a list that it waits for, as
        in ``await Promise.all([load(1), load(2)])``.
    """
    before = call.child_by_field_name("function")
    if before is not None and before.type == "await_expression":
        return True
    around = call.parent
    while around is not None and around.type in ("parenthesized_expression", "non_null_expression"):
        around = around.parent
    if around is None or around.type != "array":
        return around is not None and around.type == "await_expression"
    whole = around.parent.parent  # the call that gets the list
    return whole is not None and whole.type == "call_expression" and dotted(called(whole)) in WAITS_FOR_ALL and is_awaited(whole)


def dotted(node):
    """
    Write what a call calls as names joined by dots.

    Parameters
    ----------
    node : tree_sitter.Node or None
        The part before the brackets.

    Returns
    -------
    str
        For example ``stripe.charges.create``. A part that has no name of its own, such as the result of another call, is
        ``?``.
    """
    names, node = [], unwrapped(node)
    while node is not None and node.type == "member_expression":
        names.append(field(node, "property"))
        node = unwrapped(node.child_by_field_name("object"))
    named = node is not None and node.type in ("identifier", "this", "super")
    return ".".join([text(node) if named else "?", *reversed(names)])


def token_hash(node):
    """
    Hash code by its words, so that its place, spacing and comments don't count.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    str
        16 hexadecimal digits.
    """
    words, waiting = [], [node]
    while waiting:
        node = waiting.pop()
        if node.type == "comment":
            continue
        if node.child_count == 0 or node.type in ("string", "template_string"):
            words.append(node.text)
        else:
            waiting.extend(reversed(node.children))
    return hashlib.sha256(b"\0".join(words)).hexdigest()[:16]
