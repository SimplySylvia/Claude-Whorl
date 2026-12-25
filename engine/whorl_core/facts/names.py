"""Give every function in a file a name that stays the same when code around it moves."""

import re

from .syntax import called, dotted, field, is_awaited, text, unquoted, unwrapped

NAMED_BY = {"variable_declarator": "name", "public_field_definition": "name", "pair": "key", "assignment_expression": "left"}
"""Where the name is, for a function that is the value of something."""

CALLS_BACK = re.compile(r"^(on|once|then|catch|finally|set(Timeout|Interval|Immediate)|request\w+)$|listen|subscribe|observe|watch", re.I)
"""Names of what calls a function later. What it gives back stops that, as in ``const stop = on("open", () => …)``, and isn't the
function."""


def own_name(node):
    """
    Name a function by its own name, or by what it is given to.

    Parameters
    ----------
    node : tree_sitter.Node
        A function.

    Returns
    -------
    str
        ``load``. Or ``<map>`` for a function handed to ``map(...)``, ``<onClick>`` for one in that JSX attribute, and
        ``default`` for the file's default export.
    """
    name = node.child_by_field_name("name")
    if name is not None:
        return _key(name)
    parent = node.parent
    while parent is not None and unwrapped(parent) == node and parent != node:
        parent = parent.parent
    if parent is None:
        return "<function>"
    if parent.type in NAMED_BY:
        name = parent.child_by_field_name(NAMED_BY[parent.type])
        return _key(name) if not name.type.endswith("_pattern") else "<function>"
    if parent.type == "arguments":
        return _handed_to(parent.parent)
    if parent.type == "jsx_expression" and parent.parent.type == "jsx_attribute":  # onClick={() => …}
        return f"<{text(parent.parent.named_children[0])}>"
    return {"export_statement": "default", "return_statement": "<return>"}.get(parent.type, "<function>")


def is_key(node):
    """
    Tell whether a function is named by a key of an object.

    Parameters
    ----------
    node : tree_sitter.Node
        A function.

    Returns
    -------
    bool
        Whether it is, as in ``{ save() {} }`` and ``{ save: () => {} }``.
    """
    parent = node.parent
    while parent is not None and unwrapped(parent) == node and parent != node:
        parent = parent.parent
    in_pair = parent is not None and parent.type == "pair" and node.child_by_field_name("name") is None
    return node.type == "method_definition" or in_pair


def key_name(node):
    """
    Name what a pair or a field of a class sets.

    Parameters
    ----------
    node : tree_sitter.Node
        The pair or the field.

    Returns
    -------
    str
        The name of its key.
    """
    return _key(node.child_by_field_name(NAMED_BY[node.type]))


def _handed_to(call):
    """
    Name a function that is an argument.

    Parameters
    ----------
    call : tree_sitter.Node
        The call it is handed to.

    Returns
    -------
    str
        The name of the constant that keeps the result, as in ``const save = useCallback(() => …)``. Otherwise, the last
        name of the call, in angle brackets.
    """
    kept, to = call.parent, dotted(called(call)).split(".")[-1]
    if kept is not None and kept.type == "variable_declarator" and not is_awaited(call) and not CALLS_BACK.search(to):
        name = kept.child_by_field_name("name")
        if name.type == "identifier":
            return text(name)
    return f"<{to}>"


def _key(name):
    """
    Write a name, whatever form it has in the code.

    Parameters
    ----------
    name : tree_sitter.Node
        A name, a string in quotes, a path such as ``module.exports.run``, or a computed key.

    Returns
    -------
    str
        The name, with no spaces and no ``/`` or ``#``, which have a meaning in a full name.
    """
    if name.type == "string":
        name = unquoted(name)
    elif name.type == "member_expression":
        name = dotted(name)
    elif name.type == "computed_property_name":
        name = "[" + "".join(text(name)[1:-1].split())[:40] + "]"
    else:
        name = text(name)
    return "".join(name.split()).replace("/", "|").replace("#", "~")


def class_name(node):
    """
    Name a class.

    Parameters
    ----------
    node : tree_sitter.Node
        A class.

    Returns
    -------
    str
        Its name, or that of the constant that holds it.
    """
    if name := field(node, "name"):
        return name
    if node.parent is not None and node.parent.type == "variable_declarator":
        return _key(node.parent.child_by_field_name("name"))
    return "<class>"
