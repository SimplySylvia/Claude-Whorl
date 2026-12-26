"""Find out which other files a file needs once it runs, and whether it needs them while it loads."""

from .syntax import text, unquoted
from .variables import FUNCTIONS

TYPES = ("type_query", "nested_type_identifier")
"""Code around a name that only means its type."""

ORDER = ("load", "held", "later")
"""The ways to use a name. The first one matters most."""

CALLED = {"call_expression": "function", "new_expression": "constructor", "member_expression": "object"}
"""Code that looks inside the value of a name, with the part where the name is."""


def needs(statements, used, top):
    """
    List the imports that are still there when the code runs.

    Parameters
    ----------
    statements : list of tuple of (dict or None, tree_sitter.Node)
        Each import statement with what `modules.read_import` gave for it, and each export straight from another module with None.
    used : list of tuple of (str, tree_sitter.Node)
        Each place with a name in it, with the full name of the function it is in.
    top : str
        What the code outside every function is called.

    Returns
    -------
    list of tuple of (dict, int)
        For each, its line and these: ``from``, what it imports from; and ``use``. The use is ``load`` when code that runs while the
        file loads needs it, ``later`` when only functions do, ``runs`` when nothing is taken from it, and ``passes`` when it is only
        passed on. It is ``held`` when code that runs while the file loads only puts it somewhere, as in ``{ content: Menu }``. Then
        ``names`` has the names there, by which the other file exports them.

    Notes
    -----
    TypeScript leaves out an import whose names only stand for types, also when it doesn't say ``type``. So does this. The types
    that the constructor of a class with a decorator takes are different: NestJS and Angular read them to know what to hand over.
    """
    names = {name for found, _ in statements if found for name in found["names"]}
    uses = {}
    for function, node in used if names else ():
        name = text(node)
        if name not in names or uses.get(name) == "load":
            continue
        if node.type == "type_identifier":
            if use := _injected(node):
                uses[name] = min(use, uses.get(name, use), key=ORDER.index)
        elif not _is_type(node):
            uses[name] = min(_use(function == top, node), uses.get(name, "later"), key=ORDER.index)
    listed = []
    for found, node in statements:
        line = node.start_point.row + 1
        if found is None:
            listed.append(({"from": unquoted(node.child_by_field_name("source")), "use": "passes"}, line))
        elif not found["names"]:
            listed.append(({"from": found["from"], "use": "runs"}, line))
        elif mine := {uses[name] for name in found["names"] if name in uses}:
            use = min(mine, key=ORDER.index)
            held = {"names": sorted({given for name, given in found["names"].items() if uses.get(name) == use})} if use == "held" else {}
            listed.append(({"from": found["from"], "use": use, **held}, line))
    return listed


def _use(outside, node):
    """
    Tell how a place uses a name.

    Parameters
    ----------
    outside : bool
        Whether it is outside every function.
    node : tree_sitter.Node
        The place.

    Returns
    -------
    str
        ``load``, ``held`` or ``later``, as `needs` says.
    """
    if not (outside and _runs_at_once(node)):
        return "later"
    around = node.parent
    inside = around.child_by_field_name(CALLED[around.type]) == node if around.type in CALLED else False
    return "load" if inside or around.type in ("extends_clause", "class_heritage", "decorator") else "held"


def _injected(node):
    """
    Tell how a class needs a type that its constructor takes.

    Parameters
    ----------
    node : tree_sitter.Node
        The name of the type.

    Returns
    -------
    str or None
        ``load`` when the class has a decorator, so that its types are read as soon as it is made. ``later`` when the parameter says
        ``forwardRef``. None for any other type.
    """
    annotation = node.parent
    taken = annotation.parent if annotation.type == "type_annotation" else None
    if taken is None or taken.type not in ("required_parameter", "optional_parameter"):
        return None
    method = taken.parent.parent
    if method.type != "method_definition" or text(method.child_by_field_name("name")) != "constructor":
        return None
    owner = method.parent.parent
    around = [owner, owner.parent] if owner.parent.type == "export_statement" else [owner]
    if not any(child.type == "decorator" for one in around for child in one.children):
        return None
    return "later" if b"forwardRef" in taken.text else "load"


def _is_type(node):
    """
    Tell whether a name only stands for its type.

    Parameters
    ----------
    node : tree_sitter.Node
        A place with the name.

    Returns
    -------
    bool
        Whether it does, as in ``typeof settings`` where a type should be.
    """
    around = node.parent
    while around.type in ("member_expression", "nested_identifier", "subscript_expression"):
        around = around.parent
    return around.type in TYPES


def _runs_at_once(node):
    """
    Tell whether code outside every function runs while the file loads.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    bool
        False for the value of a field, which is made with each object of the class, and for a name that is only exported.
    """
    while node is not None and node.type not in FUNCTIONS:
        if node.type == "decorator":
            return True
        if node.type == "public_field_definition":
            return any(child.type == "static" for child in node.children)
        if node.type in ("export_specifier", "class_body"):
            return False if node.type == "export_specifier" else True
        node = node.parent
    return True
