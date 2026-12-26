"""Read what a Python class says about itself: the class it extends, and the class of each of its fields."""

from ..syntax import text
from .syntax import dotted

EITHER = ("Optional", "Annotated", "ClassVar", "Final")
"""Types that stand for the first one in their brackets."""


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
        ``extends``, the name of the first class it extends or None, and ``fields``, the name of the type of each field that has
        one. A field gets it where the class states it, or in ``__init__``: from its own type, the type of the parameter it is set
        to, or the class it is made with.
    """
    bases = node.child_by_field_name("superclasses")
    named = [base for base in bases.named_children if base.type in ("identifier", "attribute")] if bases is not None else []
    base = dotted(named[0]) if named else None
    fields = {}
    for member in node.child_by_field_name("body").named_children:
        member = member.child_by_field_name("definition") if member.type == "decorated_definition" else member
        if member.type == "function_definition" and text(member.child_by_field_name("name")) == "__init__":
            fields |= _made_in(member)
        for part in member.named_children if member.type == "expression_statement" else ():
            if part.type == "assignment" and (kind := type_name(part.child_by_field_name("type"))):
                fields[text(part.child_by_field_name("left"))] = kind
    return {"extends": None if base in (None, "object") or "?" in base else base, "fields": fields}


def _made_in(method):
    """
    Read the types of the fields that ``__init__`` sets.

    Parameters
    ----------
    method : tree_sitter.Node
        The method.

    Returns
    -------
    dict of str to str
        The type of each field, by its name. One that is set in two ways isn't there.
    """
    taken = {}
    for part in method.child_by_field_name("parameters").named_children:
        if part.type in ("typed_parameter", "typed_default_parameter"):
            name = part.child_by_field_name("name") or part.named_children[0]
            taken[text(name)] = type_name(part.child_by_field_name("type"))
    found, waiting = {}, [method.child_by_field_name("body")]
    while waiting:
        node = waiting.pop()
        waiting.extend(reversed(node.named_children))
        if node.type != "assignment" or node.child_by_field_name("left").type != "attribute":
            continue
        name, value = dotted(node.child_by_field_name("left"), "self"), node.child_by_field_name("right")
        kind = type_name(node.child_by_field_name("type"))
        if kind is None and value is not None and value.type == "identifier":
            kind = taken.get(text(value))
        elif kind is None and value is not None and value.type == "call":
            made = dotted(value.child_by_field_name("function"))
            kind = made if made.rpartition(".")[2][:1].isupper() and "?" not in made else None
        if name.count(".") == 1 and name.startswith("this."):
            found.setdefault(name[5:], set()).add(kind)
    return {name: next(iter(kinds)) for name, kinds in found.items() if len(kinds) == 1 and None not in kinds}


def type_name(stated):
    """
    Name the class that a type stands for.

    Parameters
    ----------
    stated : tree_sitter.Node or None
        The type.

    Returns
    -------
    str or None
        Such as ``Mailer`` for ``Mailer``, ``"Mailer"``, ``Optional[Mailer]`` and ``Mailer | None``. None for anything else, such as
        a list.
    """
    if stated is None:
        return None
    said = text(stated).strip().strip("'\"").replace(" ", "")
    for word in EITHER:
        if said.startswith(f"{word}[") and said.endswith("]"):
            said = said[len(word) + 1 : -1].split(",")[0]
    parts = [part for part in said.split("|") if part != "None"]
    return parts[0] if len(parts) == 1 and parts[0].replace(".", "").isidentifier() else None
