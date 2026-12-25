"""WH009: a function that nothing uses."""

import re

from ..facts.seen import Clue
from ..facts.syntax import text
from .boxes import function_picture
from .clues import clues
from .rule import Hit, Rule

NAMES = {"identifier", "shorthand_property_identifier", "type_identifier", "property_identifier", "private_property_identifier"}
"""How the grammar calls a place with a name in it."""

BY_VALUE = re.compile(r"\bthis(\s+as\s+[^\]\n]*)?\)*(\?\.|!)?\[")
"""How a method is taken by a name that is only known when the program runs, as in ``this[node.type]``."""

MODULE = {"import_statement", "export_statement"}
"""What makes a file a module, so that its functions can't be used by name from outside."""


def _look(seen):
    """
    Find functions whose name is nowhere in their file but in themselves.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each, with whether it is a method.
    """
    if not any(child.type in MODULE for child in seen.root.named_children) or seen.root.has_error:
        return
    asked = []
    for function, node in seen.functions:
        name, whole = _declared(node)
        if name is not None:
            asked.append((function, name, whole))
    if not asked:
        return
    places, waiting = {}, [seen.root]
    while waiting:
        node = waiting.pop()
        waiting.extend(node.named_children)
        if node.type in NAMES:
            places.setdefault(text(node), []).append(node.start_byte)
    strings, by_value = _strings(seen.root), BY_VALUE.search(text(seen.root)) is not None
    for function, name, whole in asked:
        inside = range(whole.start_byte, whole.end_byte)
        if all(at in inside for at in places[text(name)]) and text(name) not in strings:
            method = whole.type == "method_definition"
            if method and by_value:
                continue
            yield Clue(function, None, {"method": method}, [name.start_point.row + 1])


def _declared(node):
    """
    Find the name of a function that only its own file can use.

    Parameters
    ----------
    node : tree_sitter.Node
        The function.

    Returns
    -------
    name : tree_sitter.Node or None
        The name. None when the function is exported, is handed to something, or can be used by a name Whorl can't follow.
    whole : tree_sitter.Node or None
        All of the declaration.
    """
    nothing = None, None
    whole = node
    if node.type in ("arrow_function", "function_expression"):
        whole = node.parent
        if whole.type != "variable_declarator" or whole.child_by_field_name("name").type != "identifier":
            return nothing
    elif node.type == "method_definition":
        name = node.child_by_field_name("name")
        private = any(child.type == "accessibility_modifier" and text(child) == "private" for child in node.children)
        decorated = node.prev_named_sibling is not None and node.prev_named_sibling.type == "decorator"
        special = any(child.type in ("get", "set", "override_modifier") for child in node.children)
        ours = name.type == "private_property_identifier" or (private and name.type == "property_identifier")
        return (name, node) if ours and not special and not decorated and text(name) != "constructor" else nothing
    elif node.type not in ("function_declaration", "generator_function_declaration"):
        return nothing
    name = whole.child_by_field_name("name")
    outer = whole.parent if whole.type == "variable_declarator" else whole
    if outer.parent.type in ("export_statement", "ambient_declaration") or text(name).startswith("_"):
        return nothing
    return name, whole


def _strings(root):
    """
    List the words in a file that stand alone in a string.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of the file.

    Returns
    -------
    set of str
        For example ``save``, from ``this["save"]``.
    """
    return set(re.findall(r"['\"`](\w+)['\"`]", text(root)))


def _hits(db):
    """
    Show each function.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each.
    """
    for clue in clues(db, "WH009"):
        [last] = db.execute("SELECT last_line FROM nodes WHERE id = ?", (clue.node,)).fetchone()
        picture, line = function_picture(db, clue.node), clue.lines[0]
        box = picture["nodes"][0]
        what = "It is private" if clue.data["method"] else "It isn't exported"
        marks = [{"line": line, "kind": "cause", "step": 1, "note": "nothing uses it"}]
        marks.append({"line": line, "end_line": last, "kind": "span"})
        why = [f"Its name is nowhere else in the file (L{line}).", f"{what}, so no other file can use it."]
        yield Hit(picture, [(box["id"], f"{box['label']}: nothing uses it")], why, marks)


RULE = Rule(
    "WH009",
    "Function that nothing uses",
    "low",
    (
        "It may be kept for something that is still being written, or be used in code that is switched off with a comment.",
        "A test may call a private method anyway.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
