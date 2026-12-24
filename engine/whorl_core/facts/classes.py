"""Read what a class says about itself: the class it extends, and the class of each of its fields."""

from .syntax import dotted, field, text, unwrapped


def read_class(node):
    """
    Read a class, without its methods.

    Parameters
    ----------
    node : tree_sitter.Node
        The class.

    Returns
    -------
    dict
        ``extends``, the name of the class it extends or None, and ``fields``, the name of the type of each field that states
        one. A constructor parameter with ``private`` or the like in front is a field too.
    """
    extends = next((clause for part in node.children for clause in part.children if clause.type == "extends_clause"), None)
    base = None if extends is None else dotted(extends.child_by_field_name("value"))
    fields = {}
    for member in node.child_by_field_name("body").named_children:
        if member.type == "public_field_definition":
            fields[field(member, "name")] = _type_of(member)
        elif member.type == "method_definition" and field(member, "name") == "constructor":
            for part in member.child_by_field_name("parameters").named_children:
                if any(child.type in ("accessibility_modifier", "readonly") for child in part.children):
                    fields[field(part, "pattern")] = _type_of(part)
    known = {name: kind for name, kind in fields.items() if kind}
    return {"extends": None if base is None or "?" in base else base, "fields": known}


def _type_of(member):
    """
    Name the type of a field.

    Parameters
    ----------
    member : tree_sitter.Node
        A field, or a parameter that makes one.

    Returns
    -------
    str or None
        The type it states, or the class it is made with. None for anything other than a single name.
    """
    stated = member.child_by_field_name("type")
    if stated is not None:
        kind = stated.named_children[0] if stated.named_children else None
        if kind is not None and kind.type == "generic_type":
            kind = kind.child_by_field_name("name")
        return text(kind) if kind is not None and kind.type in ("type_identifier", "nested_type_identifier") else None
    value = unwrapped(member.child_by_field_name("value"))
    if value is None or value.type != "new_expression":
        return None
    made = dotted(value.child_by_field_name("constructor"))
    return None if "?" in made else made
