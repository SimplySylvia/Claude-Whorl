"""Where Python code asks for a web address."""

import re

from ...facts.python.syntax import dotted
from ...facts.seen import Clue
from ...facts.syntax import text
from ..asks import HOLE, split
from .values import given

ASKS = re.compile(r"(^|\.)(requests|httpx|http|\w*client|\w*session|api)\.(get|post|put|patch|delete|head|request)$", re.I)
"""What a call is named that asks for an address."""

CODE = re.compile(r"\$\{([^}]*)\}")
"""Code in the place of a text, as `values.Values.read` gives it."""

FUNCTIONS = ("function_definition", "lambda")


def look_at_asks(seen, values):
    """
    Note the calls that ask for a web address.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.
    values : values.Values
        Reads the texts in it.

    Yields
    ------
    facts.seen.Clue
        ``ask``, as `entries.asks.look_at_asks` says. ``base`` is the code of a setting that the address starts with.
    """
    for function, listed in seen.calls.items():
        for _, call in listed:
            name = dotted(call.child_by_field_name("function"))
            verb = ASKS.search(name)
            if not verb or call.parent.type == "decorator":  # @http.get("/users") answers, and doesn't ask
                continue
            placed, named = given(call)
            method = verb[3].upper()
            if method == "REQUEST":
                said = placed.pop(0) if len(placed) > 1 else named.get("method")
                method = values.read(said, function).upper() if said is not None and said.type == "string" else None
            where = placed[0] if placed else named.get("url")
            if where is None or not (address := _address(where, function, values)):
                continue
            base = CODE.match(address)
            if found := split(CODE.sub(HOLE, address)):
                data = {"is": "ask", "call": name, "method": method, "from": found[0], "path": found[1]}
                if found[0] == HOLE and base:
                    data["base"] = base[1]
                yield Clue(function, None, data, [call.start_point.row + 1])


def _address(node, function, values):
    """
    Read an address, also when a variable of the function holds it.

    Parameters
    ----------
    node : tree_sitter.Node
        What the call is given.
    function : str
        The function it is in.
    values : values.Values
        Reads the texts in the file.

    Returns
    -------
    str
        The text, with ``${…}`` for each part that is only known when the code runs. Empty when it isn't made of text.
    """
    if node.type == "identifier":
        around = node
        while around.parent is not None and around.type not in FUNCTIONS:
            around = around.parent
        made, waiting = [], [around]
        while waiting:
            part = waiting.pop()
            if part.type == "assignment" and text(part.child_by_field_name("left")) == text(node):
                made.append(part.child_by_field_name("right"))
            waiting.extend(part.named_children)
        if len(made) == 1 and made[0] is not None:
            node = made[0]
    if node.type not in ("string", "concatenated_string", "binary_operator", "parenthesized_expression", "identifier"):
        return ""
    return values.read(node, function)
