"""Say which functions a value runs, such as the handler in ``withAuth(async () => …)``."""

import re

from ..facts.modules import names_in
from ..facts.seen import Clue
from ..facts.syntax import called, dotted, given, text, unwrapped
from ..facts.variables import FUNCTIONS

NAMES = ("identifier", "member_expression")

SERVES = re.compile(r"app|api|server|route|hono|express", re.I)
"""What a function is called that may make a router, so that not every variable has to be kept."""


def runs(value, functions, inside=False):
    """
    List the functions that a value runs or is made with.

    Parameters
    ----------
    value : tree_sitter.Node or None
        The value.
    functions : dict of int to str
        Every function's full name in the file, by its node's id.
    inside : bool, optional
        Whether the value is only a part of the one that is asked about.

    Returns
    -------
    list of dict
        ``here``, the full name of a function in this file, or ``name``, a name to follow. A call gives what it is handed, or
        what it calls when that is nothing and the call is the whole value. Some names turn out to be no
        function, such as a schema's.
    """
    value = unwrapped(value)
    if value is None:
        return []
    if value.type in FUNCTIONS:
        return [{"here": functions[value.id]}] if value.id in functions else []
    if value.type in NAMES:
        name = dotted(value)
        return [] if name.startswith("?") else [{"name": name}]
    if value.type == "call_expression":
        what = unwrapped(called(value))
        if what is not None and what.type == "member_expression" and dotted(what).endswith(".bind"):
            return runs(what.child_by_field_name("object"), functions)  # controller.show.bind(controller)
        handed = [found for part in given(value) for found in runs(part, functions, True)]
        return handed or ([] if inside else runs(what, functions))
    parts = {"object": value.named_children, "array": value.named_children}.get(value.type, [])
    inside = [part.child_by_field_name("value") if part.type == "pair" else part for part in parts]
    return [found for part in inside for found in runs(part, functions, True)]


def look_at_values(seen):
    """
    Note what the variables at the top of a file stand for, when that is another function or something made with one.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        ``variable``, the name, and what it runs as names. Another, a ``maker``, with what is called to make it when that
        may be a router.
    """
    functions = {node.id: name for name, node in seen.functions}
    for part in seen.root.named_children:
        declared = part.child_by_field_name("declaration") if part.type == "export_statement" else part
        if declared is None or declared.type not in ("lexical_declaration", "variable_declaration"):
            continue
        for item in declared.named_children:
            value = unwrapped(item.child_by_field_name("value")) if item.type == "variable_declarator" else None
            if value is None or value.type not in (*NAMES, "call_expression"):
                continue
            names = runs(value, functions)
            maker = unwrapped(called(value)) if value.type == "call_expression" else None
            if maker is not None and SERVES.search(dotted(maker)) and item.child_by_field_name("name").type == "identifier":
                name = text(item.child_by_field_name("name"))
                yield Clue("<file>", None, {"is": "maker", "variable": name}, [item.start_point.row + 1], [{"name": dotted(maker)}])
            for name in names_in(item.child_by_field_name("name")):
                if names and names != [{"here": name}]:
                    yield Clue("<file>", None, {"is": "value", "variable": name}, [item.start_point.row + 1], names)
