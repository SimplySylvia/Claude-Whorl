"""Read an object that is written out in the code."""

from ..facts.syntax import text, unquoted, unwrapped


def name_of(key):
    """
    Read the name of a field.

    Parameters
    ----------
    key : tree_sitter.Node
        The name as it is written, which may be in quotes.

    Returns
    -------
    str
        The name.
    """
    return unquoted(key) if key.type == "string" else text(key)


def fields(made):
    """
    Read an object.

    Parameters
    ----------
    made : tree_sitter.Node
        The object.

    Returns
    -------
    dict of str to tree_sitter.Node
        What each name stands for. ``{ id }`` has the name itself.
    """
    found = {}
    for part in made.named_children:
        if part.type == "pair":
            found[name_of(part.child_by_field_name("key"))] = unwrapped(part.child_by_field_name("value"))
        elif part.type == "shorthand_property_identifier":
            found[text(part)] = part
    return found
