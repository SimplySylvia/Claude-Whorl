"""Read the imports of a Python file, and whether it needs them while it loads."""

from ..syntax import text

MARK = "py:"
"""What a module's name starts with in the facts, so that it isn't taken for a package of npm."""


def read_imports(node):
    """
    Read one import statement.

    Parameters
    ----------
    node : tree_sitter.Node
        ``import …`` or ``from … import …``.

    Returns
    -------
    list of tuple of (str, dict of str to str)
        Each module and the names it gives, as `whorl_core/facts/README.md` has them. ``*`` stands for the module itself.
        ``import app.mail`` gives the name ``app``.
    list of tuple of (str, str or None)
        What the file needs for it: each module, and the name taken from it, ``*`` for all.
    """
    if node.type == "import_from_statement":
        module = MARK + "".join(text(node.child_by_field_name("module_name")).split())
        if any(part.type == "wildcard_import" for part in node.named_children):
            return [(module, {"*": "*"})], [(module, "*")]
        names = {}
        for part in node.children_by_field_name("name"):
            own, given = _parts(part)
            names[own] = given
        return [(module, names)], [(module, name) for name in names.values()]
    found, needed = [], []
    for part in node.children_by_field_name("name"):
        own, given = _parts(part)
        whole = part.type == "aliased_import"
        found.append((MARK + (given if whole else given.partition(".")[0]), {own if whole else own.partition(".")[0]: "*"}))
        needed.append((MARK + given, None))
    return found, needed


def _parts(part):
    """
    Read one name of an import.

    Parameters
    ----------
    part : tree_sitter.Node
        ``mail`` or ``mail as post``.

    Returns
    -------
    tuple of (str, str)
        The name here and the name there.
    """
    name = part.child_by_field_name("name") if part.type == "aliased_import" else part
    own = part.child_by_field_name("alias") if part.type == "aliased_import" else part
    return text(own), "".join(text(name).split())


def is_for_types(node):
    """
    Tell whether code only runs while a tool checks the types.

    Parameters
    ----------
    node : tree_sitter.Node
        An ``if`` statement.

    Returns
    -------
    bool
        Whether it asks for ``TYPE_CHECKING``.
    """
    return text(node.child_by_field_name("condition")).rpartition(".")[2] == "TYPE_CHECKING"
