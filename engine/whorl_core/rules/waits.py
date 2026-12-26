"""Note how long code is willing to wait for an answer, for the rule about platforms that give up earlier."""

import re

from ..facts.seen import Clue
from ..facts.syntax import called, dotted, field, given, text, unwrapped
from .objects import fields

CLIENTS = re.compile(r"axios|got|ky|ofetch|undici|node-fetch|superagent|needle|openai|@anthropic-ai/sdk|stripe")
"""Packages whose calls take a ``timeout`` in milliseconds."""

MAY_WAIT = (b"imeout", b"abort")
"""What stands in a file that says how long it waits."""


def look(seen):
    """
    Note each time limit in a file.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        ``ms``, how long. ``call`` is the number of the call that has it as an option, which only counts when it leads to one of
        `CLIENTS`. Without it, the limit is a signal, or a timer that aborts.
    """
    if not any(word in seen.root.text for word in MAY_WAIT):
        return
    for function, listed in seen.calls.items():
        for number, call in listed:
            name, handed = dotted(called(call)) if called(call) is not None else "", given(call)
            line = [call.start_point.row + 1]
            if name == "AbortSignal.timeout" and handed:
                if ms := amount(handed[0], seen):
                    yield Clue(function, None, {"ms": ms}, line)
            elif name == "setTimeout" and len(handed) == 2 and re.search(r"\babort\(", text(handed[0])):
                if ms := amount(handed[1], seen):
                    yield Clue(function, None, {"ms": ms}, line)
            else:
                for part in handed:
                    limit = fields(part).get("timeout") if part.type == "object" else None
                    if limit is not None and (ms := amount(limit, seen)):
                        yield Clue(function, None, {"ms": ms, "call": number}, line)


def amount(node, seen, deep=0):
    """
    Work out a number.

    Parameters
    ----------
    node : tree_sitter.Node
        A number, a product of numbers, or the name of a constant of the file.
    seen : facts.seen.Seen
        The file.
    deep : int, optional
        How many names led here.

    Returns
    -------
    float or None
        None when the file doesn't say it, or says several.
    """
    node = unwrapped(node)
    if node.type == "number":
        said = text(node).replace("_", "")
        return float(said) if re.fullmatch(r"\d+(\.\d+)?(e\d+)?", said) else None
    if node.type == "binary_expression" and field(node, "operator") == "*":
        sides = [amount(node.child_by_field_name(side), seen, deep) for side in ("left", "right")]
        return None if None in sides else sides[0] * sides[1]
    if node.type != "identifier" or deep > 2:
        return None
    made = [
        one.child_by_field_name("value")
        for statement in seen.root.named_children
        for part in [statement.child_by_field_name("declaration") or statement]
        if part.type == "lexical_declaration" and text(part).startswith("const")
        for one in part.named_children
        if one.type == "variable_declarator" and field(one, "name") == text(node)
    ]
    return amount(made[0], seen, deep + 1) if len(made) == 1 and made[0] is not None else None
