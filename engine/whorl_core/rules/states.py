"""What the rules about statuses have in common: which names a type gives, and where it is written down."""

import re

from ..facts.syntax import text, unquoted, unwrapped
from ..facts.variables import FUNCTIONS

NOTHING = ("null", "undefined")
"""What a type may allow beside its names."""

COMPARES = {"===", "!==", "==", "!="}
"""Ways to look at a value."""

TEXT = ["string"]
"""What `parts` gives for a value that can be any text."""

FROM_CONSTANT = re.compile(
    r"z\.(?:infer|output)<\s*typeof\s+(\w+)\s*>|\(?\s*typeof\s+(\w+)\s*\)?\s*\[\s*(?:number|keyof\s+typeof\s+\w+)\s*\]"
)
"""A type made from a constant: ``z.infer<typeof Status>``, or ``(typeof STATUSES)[number]``."""


def declared(root):
    """
    List the types of a file that give a fixed set of names.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of the file.

    Yields
    ------
    tuple of (str, list of str or str, int)
        The type's name, the names it gives, and its line. An ``enum`` and a constant object ``as const`` give names such as
        ``Status.Paid``. A type such as ``"paid" | "open"``, a constant list ``as const`` and a ``z.enum`` give ``"paid"``, with
        the quotes, and so does ``{ kind: "paid" } | { kind: "open" }``. For a type made from a constant, the constant's name is
        there in place of the names.
    """
    for node in root.named_children:
        if node.type == "export_statement":
            node = node.child_by_field_name("declaration")
        if node is None:
            continue
        found = []
        if node.type == "type_alias_declaration":
            value = node.child_by_field_name("value")
            made = FROM_CONSTANT.fullmatch(text(value))
            found = [(node, (made[1] or made[2]) if made else choices(value) or _tags(value))]
        elif node.type == "enum_declaration":
            found = [(node, _members(node))]
        elif node.type == "lexical_declaration":
            found = [(part, _constant(part)) for part in node.named_children if part.type == "variable_declarator"]
        for part, gives in found:
            if gives and (isinstance(gives, str) or len(gives) > 1):
                yield text(part.child_by_field_name("name")), gives, part.start_point.row + 1


def choices(stated):
    """
    List the texts that a type allows.

    Parameters
    ----------
    stated : tree_sitter.Node
        The type.

    Returns
    -------
    list of str or None
        Each in double quotes, in the order of the code. None when the type allows anything else, apart from nothing at all.
    """
    found, waiting = [], [stated]
    while waiting:
        node = waiting.pop()
        if node.type in ("union_type", "parenthesized_type", "type_annotation"):
            waiting.extend(reversed(node.named_children))
        elif node.type == "literal_type" and node.named_children and node.named_children[0].type == "string":
            found.append(f'"{unquoted(node.named_children[0])}"')
        elif node.type != "comment" and text(node) not in NOTHING:
            return None
    return found


def parts(stated):
    """
    Take a type apart into texts and names of other types.

    Parameters
    ----------
    stated : tree_sitter.Node
        The type.

    Returns
    -------
    list of str or None
        Such as ``Status`` and ``"paid"`` for ``Status | "paid" | null``, and ``string`` for any text. None when it has anything
        else.
    """
    found, waiting = [], [stated]
    while waiting:
        node = waiting.pop()
        if node.type in ("union_type", "parenthesized_type", "type_annotation"):
            waiting.extend(reversed(node.named_children))
        elif node.type == "type_identifier" or text(node) == "string":
            found.append(text(node))
        elif text(node) not in NOTHING and node.type != "comment":
            inside = choices(node)
            if not inside:
                return None
            found += inside
    return found


def shapes(root):
    """
    List the types of a file, and what they say about the fields that hold texts or names.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of the file.

    Yields
    ------
    tuple of (str, dict of str to list of str, int)
        The name of a type or a class, its fields, each with its type as `parts` gives it, and its line. A type without such
        fields is there too, so that two types with the same name can be told.
    """
    for node in root.named_children:
        if node.type == "export_statement":
            node = node.child_by_field_name("declaration") or node
        if node.type not in ("interface_declaration", "type_alias_declaration", "class_declaration"):
            continue
        body = node.child_by_field_name("body") or node.child_by_field_name("value")
        fields = {}
        for field in body.named_children if body.type in ("interface_body", "object_type", "class_body") else ():
            kind = field.child_by_field_name("type") if field.type in ("property_signature", "public_field_definition") else None
            found = None if kind is None else parts(kind)
            if found:
                fields[text(field.child_by_field_name("name"))] = found
        yield text(node.child_by_field_name("name")), fields, node.start_point.row + 1


def named(value):
    """
    Read a value as one of the names of a type.

    Parameters
    ----------
    value : tree_sitter.Node
        The value.

    Returns
    -------
    str or None
        Such as ``"paid"`` or ``Status.Paid``. None when it is something else.
    """
    value = unwrapped(value)
    if value.type == "string":
        return f'"{unquoted(value)}"'
    if value.type == "member_expression" and value.child_by_field_name("object").type == "identifier":
        return text(value).replace("?", "")
    return None


def uses(function):
    """
    Find what a function compares a value with, or gives to it.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.

    Yields
    ------
    tuple of (tree_sitter.Node, tree_sitter.Node, bool)
        The value, what it is compared with or given, and whether the code gives it.
    """
    waiting = [function]
    while waiting:
        node = waiting.pop()
        if node.type == "binary_expression" and text(node.child_by_field_name("operator")) in COMPARES:
            yield node.child_by_field_name("left"), node.child_by_field_name("right"), False
        elif node.type == "assignment_expression":
            yield node.child_by_field_name("left"), node.child_by_field_name("right"), True
        elif node.type == "switch_case":
            yield node.parent.parent.child_by_field_name("value"), node.child_by_field_name("value"), False
        if node == function or node.type not in FUNCTIONS:
            waiting.extend(reversed(node.named_children))


def kind_of(value, variables):
    """
    Find what the code says about the type of a value.

    Parameters
    ----------
    value : tree_sitter.Node
        A name, or one with a field, such as ``order.status``.
    variables : facts.variables.Variables
        The variables of the file.

    Returns
    -------
    list of str or None
        The type, as `parts` gives it. None when the code doesn't say, or the value is something else.
    str or None
        The field of that type.
    """
    owner = value.child_by_field_name("object") if value.type == "member_expression" else value
    if owner.type != "identifier":
        return None, None
    kind, field = variables.stated(owner)
    if kind is None or (field and owner != value):
        return None, None
    return parts(kind), field if owner == value else text(value.child_by_field_name("property"))


def nearest(places, file):
    """
    Choose the places that a name in a file stands for.

    Parameters
    ----------
    places : sequence of tuple
        All places with the name. Each starts with its file.
    file : str
        The file that uses it.

    Returns
    -------
    sequence of tuple
        The ones in the file itself, or all when it has none.
    """
    return [place for place in places if place[0] == file] or places


def names_of(of, file, types):
    """
    List the names that a value can have.

    Parameters
    ----------
    of : list of str
        Its type, as `parts` gives it.
    file : str
        The file that uses it.
    types : dict of str to list of tuple of (str, list of str or str or None, int)
        The file, the names and the line of each type, by its name.

    Returns
    -------
    tuple of (list of str, str) or None
        The names, and where they are written. None when that isn't sure, as when two types have the same name.
    """
    names, places = [], []
    for part in of:
        if part.startswith('"'):
            names.append(part)
            continue
        found = nearest(types.get(part, ()), file)
        gives = found[0][1] if len(found) == 1 else None
        if isinstance(gives, str):  # type Status = (typeof STATUSES)[number]
            constants = nearest(types.get(gives, ()), found[0][0])
            gives = constants[0][1] if len(constants) == 1 else None
        if not isinstance(gives, list) or not gives[0].startswith('"'):
            return None
        names += gives
        places.append(f"{part}, {found[0][0]}:{found[0][2]}")
    return names, "; ".join(places) or "written in place"


def _tags(stated):
    """
    List the names that tell the shapes of a type apart.

    Parameters
    ----------
    stated : tree_sitter.Node
        The type.

    Returns
    -------
    list of str or None
        Such as ``"paid"`` and ``"open"`` for ``{ kind: "paid" } | { kind: "open" }``. None when a shape is written elsewhere,
        or when no field has a name in every shape.
    """
    shapes, waiting = [], [stated]
    while waiting:
        node = waiting.pop()
        if node.type in ("union_type", "parenthesized_type"):
            waiting.extend(reversed(node.named_children))
        elif node.type == "object_type":
            fields = [part for part in node.named_children if part.type == "property_signature"]
            fields = [(text(part.child_by_field_name("name")), part.child_by_field_name("type")) for part in fields]
            shapes.append({name: choices(kind) for name, kind in fields if kind is not None})
        elif node.type != "comment":
            return None
    for name in shapes[0] if len(shapes) > 1 else ():
        if all(shape.get(name) for shape in shapes):
            return list(dict.fromkeys(state for shape in shapes for state in shape[name]))
    return None


def _members(node):
    """
    List the members of an ``enum``.

    Parameters
    ----------
    node : tree_sitter.Node
        The enum.

    Returns
    -------
    list of str
        Such as ``Status.Paid``.
    """
    parts = node.child_by_field_name("body").named_children
    parts = [part.child_by_field_name("name") if part.type == "enum_assignment" else part for part in parts]
    return [f"{text(node.child_by_field_name('name'))}.{text(part)}" for part in parts if part.type == "property_identifier"]


def _constant(node):
    """
    List the names that a constant gives.

    Parameters
    ----------
    node : tree_sitter.Node
        A part of a declaration.

    Returns
    -------
    list of str or None
        Such as ``Status.Paid`` for ``{ Paid: "paid" } as const``, and ``"paid"`` for ``["paid"] as const`` and for
        ``z.enum(["paid"])``. None when it is something else.
    """
    name, value = node.child_by_field_name("name"), node.child_by_field_name("value")
    if value is None or name.type != "identifier":
        return None
    if value.type == "call_expression" and text(value.child_by_field_name("function")) == "z.enum":
        made = value.child_by_field_name("arguments").named_children[:1]
        return _texts(made[0]) if made else None
    if value.type != "as_expression" or not text(value).endswith("const"):
        return None
    made = unwrapped(value)
    if made.type != "object":
        return _texts(made)
    pairs = [part for part in made.named_children if part.type != "comment"]
    if any(pair.type != "pair" or pair.child_by_field_name("value").type not in ("string", "number") for pair in pairs):
        return None
    return [f"{text(name)}.{text(pair.child_by_field_name('key'))}" for pair in pairs]


def _texts(made):
    """
    List the texts of a list.

    Parameters
    ----------
    made : tree_sitter.Node
        A value.

    Returns
    -------
    list of str or None
        Each in double quotes. None when it isn't a list, or has anything else.
    """
    parts = [part for part in made.named_children if part.type != "comment"]
    if made.type != "array" or any(part.type != "string" for part in parts):
        return None
    return [f'"{unquoted(part)}"' for part in parts]
