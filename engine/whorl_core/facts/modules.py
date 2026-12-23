"""Read a file's imports and exports."""

from .syntax import field, text, unquoted, unwrapped

TYPES_ONLY = ("interface_declaration", "type_alias_declaration", "ambient_declaration")
"""Declarations that are gone once the code runs."""


def read_import(node):
    """
    Read an import statement.

    Parameters
    ----------
    node : tree_sitter.Node
        An ``import_statement``.

    Returns
    -------
    dict or None
        ``from``, the module as written, and ``names``, what the module calls each thing by its name in this file.
        ``default`` stands for the default export and ``*`` for the whole module. None when it only imports types.
    """
    if _is_type(node):
        return None
    source = node.child_by_field_name("source")
    names = {}
    for clause in node.named_children:
        if clause.type == "import_require_clause":  # import x = require("y")
            source = clause.child_by_field_name("source")
            names[text(clause.named_children[0])] = "*"
        elif clause.type == "import_clause":
            for part in clause.named_children:
                names.update(_imported(part))
    if source is None:
        return None
    # `import { type A } from "x"` imports nothing that runs, but `import "x"` runs all of x.
    if not names and any(clause.type == "import_clause" for clause in node.named_children):
        return None
    return {"from": unquoted(source), "names": names}


def _imported(part):
    """
    Read one part of an import: a default name, a whole module, or a list in braces.

    Parameters
    ----------
    part : tree_sitter.Node
        A child of an ``import_clause``.

    Returns
    -------
    dict of str to str
        What the module calls each thing, by its name here.
    """
    if part.type == "identifier":
        return {text(part): "default"}
    if part.type == "namespace_import":
        return {text(part.named_children[-1]): "*"}
    items = [item for item in part.named_children if item.type == "import_specifier" and not _is_type(item)]
    return {field(item, "alias") or field(item, "name"): field(item, "name") for item in items}


def read_export(node, exports, passed_on):
    """
    Read an export statement into the file's two lists.

    Parameters
    ----------
    node : tree_sitter.Node
        An ``export_statement``.
    exports : dict of str to str
        The name in this file of each thing it exports, by the name others use. It is added to.
    passed_on : list of dict
        What it exports straight from another module: ``from``, ``name`` and ``as``. It is added to.
    """
    if _is_type(node):
        return
    source = node.child_by_field_name("source")
    items = [
        (field(item, "name"), field(item, "alias") or field(item, "name"))
        for clause in node.named_children
        if clause.type == "export_clause"
        for item in clause.named_children
        if item.type == "export_specifier" and not _is_type(item)
    ]
    if source is not None:
        spaces = [text(part.named_children[-1]) for part in node.named_children if part.type == "namespace_export"]
        if not items and not any(part.type == "export_clause" for part in node.named_children):
            items = [("*", spaces[0] if spaces else "*")]
        passed_on.extend({"from": unquoted(source), "name": name, "as": given} for name, given in items)
        return
    exports.update({given: name for name, given in items})
    exports.update(_declared(node))


def _declared(node):
    """
    Read what an export statement declares or gives as the default.

    Parameters
    ----------
    node : tree_sitter.Node
        An ``export_statement`` with no source.

    Returns
    -------
    dict of str to str
        The name in this file by the name others use. A default with no name of its own is called ``default``.
    """
    default = any(child.type == "default" for child in node.children)
    value = unwrapped(node.child_by_field_name("value"))
    if value is not None:
        return {"default": text(value) if value.type == "identifier" else "default"}
    declared = node.child_by_field_name("declaration")
    if declared is None or declared.type in TYPES_ONLY:
        return {}
    if declared.type in ("lexical_declaration", "variable_declaration"):
        names = [name for item in declared.named_children for name in names_in(item.child_by_field_name("name"))]
        return {name: name for name in names}
    name = field(declared, "name")
    if default:
        return {"default": name or "default"}
    return {name: name} if name else {}


def names_in(pattern):
    """
    List the names that a declaration or a parameter gives a value to.

    Parameters
    ----------
    pattern : tree_sitter.Node or None
        A name, or a pattern that takes a value apart.

    Returns
    -------
    list of str
        The names. A default value inside the pattern isn't one.
    """
    found, waiting = [], [pattern] if pattern is not None else []
    while waiting:
        node = waiting.pop()
        if node.type in ("identifier", "shorthand_property_identifier_pattern"):
            found.append(text(node))
        elif node.type == "pair_pattern":
            waiting.append(node.child_by_field_name("value"))
        elif node.type in ("assignment_pattern", "object_assignment_pattern"):
            waiting.append(node.child_by_field_name("left"))
        elif node.type in ("object_pattern", "array_pattern", "rest_pattern"):
            waiting.extend(reversed(node.named_children))
    return found


def _is_type(node):
    """
    Tell whether an import or export is of types only.

    Parameters
    ----------
    node : tree_sitter.Node
        The statement, or one item in its braces.

    Returns
    -------
    bool
        Whether the word ``type`` or ``typeof`` stands before the names.
    """
    return any(child.type in ("type", "typeof") for child in node.children)
