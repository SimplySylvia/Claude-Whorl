"""Small questions about the syntax tree of a Python file."""

import hashlib
import re

from ..syntax import text

HOLDS = re.compile(
    r"^(time\.sleep|requests\.\w+|httpx\.(get|post|put|patch|delete|head|request|stream)|subprocess\.(run|call|check_\w+)"
    r"|urllib\.request\.\w+|urlopen|socket\.create_connection|stripe(\.\w+){2,})$"
)
"""Calls that let the code around them wait without an ``await``."""

DATABASE = re.compile(
    r"(^|\.)(\w*session|db|database|conn|connection|cursor|cur|engine)\.(exec|execute|executemany|scalars?|scalar_one\w*|query|commit"
    r"|fetch(one|all|many)|bulk_\w+)$|\.objects\.\w+$"
)
"""The same for a database, by the names that SQLAlchemy, Django and the drivers have for what asks it."""


def dotted(node, itself=None):
    """
    Write what a call calls as names joined by dots.

    Parameters
    ----------
    node : tree_sitter.Node or None
        The part before the brackets.
    itself : str, optional
        What the method around it calls its own object, mostly ``self``.

    Returns
    -------
    str
        For example ``stripe.Charge.create``. The method's own object is ``this`` and ``super()`` is ``super``, as in the facts of
        a TypeScript file. A part with no name of its own, such as the result of another call, is ``?``.
    """
    names = []
    while node is not None and node.type == "attribute":
        names.append(text(node.child_by_field_name("attribute")))
        node = node.child_by_field_name("object")
    first = "?"
    if node is not None and node.type == "identifier":
        first = "this" if text(node) == itself else text(node)
    elif node is not None and node.type == "call" and text(node.child_by_field_name("function")) == "super":
        first = "super"
    return ".".join([first, *reversed(names)])


def names_in(node):
    """
    List the names that a pattern gives a value to.

    Parameters
    ----------
    node : tree_sitter.Node or None
        What is left of a ``=``, after a ``for`` or an ``as``, or a parameter.

    Returns
    -------
    list of str
        The names. ``order.total`` and ``rows[0]`` make none.
    """
    found, waiting = [], [node]
    while waiting:
        node = waiting.pop()
        if node is None or node.type in ("attribute", "subscript", "type", "call"):
            continue
        if node.type == "identifier":
            found.append(text(node))
        elif node.type in ("default_parameter", "typed_default_parameter"):
            waiting.append(node.child_by_field_name("name"))
        else:
            waiting.extend(reversed(node.named_children))
    return found


def is_awaited(call):
    """
    Tell whether the code waits for a call.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    bool
        True with an ``await``, and for the calls that are known to hold the code up without one.
    """
    name = dotted(call.child_by_field_name("function"))
    if call.parent.type == "await" or HOLDS.match(name) or DATABASE.search(name):
        return True
    handed = [part for part in call.child_by_field_name("arguments").named_children if part.type != "comment"]
    if name.endswith(".save"):  # order.save(update_fields=["status"]), and not picture.save("a.png")
        return all(part.type == "keyword_argument" for part in handed)
    is_get = name.endswith("session.get") and len(handed) > 1  # session.get(Order, id), and not session.get("user")
    return is_get and text(handed[0])[:1].isupper()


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
        16 hexadecimal digits. Which lines belong to a block does count, since only the spaces before them say so.
    """
    words, waiting = [], [node]
    while waiting:
        node = waiting.pop()
        if isinstance(node, bytes):
            words.append(node)
        elif node.child_count == 0 or node.type == "string":
            words.append(node.text)
        elif node.type != "comment":
            inside = [child for child in node.children if child.type != "comment"]
            waiting.extend(reversed([b"{", *inside, b"}"] if node.type == "block" else inside))
    return hashlib.sha256(b"\0".join(words)).hexdigest()[:16]
