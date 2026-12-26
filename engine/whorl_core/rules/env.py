"""Note which settings the code reads from its surroundings, for the rule about those that nothing sets."""

import re

from ..facts.seen import Clue
from ..facts.syntax import called, dotted, field, given, text, unquoted

READS = b"process.env"
"""What stands in a file that reads one."""

GUARDS = ("??", "||", "&&", "===", "!==", "==", "!=")
"""Signs between two values after which it is no harm when the first is missing."""

STOPS = r"if\s*\(\s*!\s*{}\s*\)\s*\{{?\s*(throw\b|process\.exit\()"
"""How code looks that ends the program without the setting, when it runs while the file loads."""

TELLS = re.compile(r"(?i)(new )?[\w.]*(error|exception)|(console|[\w.]*log(ger)?)(\.\w+)?")
"""Calls that only tell someone something, so that a text for them may well say ``undefined``."""

AROUND = ("parenthesized_expression", "as_expression", "satisfies_expression", "non_null_expression")
"""What can stand around a value and changes nothing."""


def look(seen):
    """
    Note each setting that a file reads.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        ``name``, that of the setting, and its ``use``, from `_use`.
    """
    if READS not in seen.root.text:
        return
    names = {node.id: name for name, node in seen.functions}
    for node in _reads(seen.root):
        index = node.child_by_field_name("index")
        name = field(node, "property") or (unquoted(index) if index is not None and index.type == "string" else "")
        if re.fullmatch(r"\w+", name):
            function = _function(node, names)
            yield Clue(function, None, {"name": name, "use": _use(node, function, seen)}, [node.start_point.row + 1])


def _reads(root):
    """
    Find each place where a setting is named.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of a file.

    Yields
    ------
    tree_sitter.Node
        ``process.env.NAME`` or ``process.env["NAME"]``, in the order of the code.
    """
    waiting = [root]
    while waiting:
        node = waiting.pop()
        if node.type in ("member_expression", "subscript_expression") and field(node, "object") == "process.env":
            yield node
        elif READS in node.text:
            waiting += reversed(node.named_children)


def _function(node, names):
    """
    Find the function that some code is in.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.
    names : dict of int to str
        The full name of each function of the file, by its node's id.

    Returns
    -------
    str
        Its full name.
    """
    while node is not None and node.id not in names:
        node = node.parent
    return names[node.id] if node is not None else "<file>"


def _use(node, function, seen):
    """
    Tell whether the code can do without a setting.

    Parameters
    ----------
    node : tree_sitter.Node
        Where it is read.
    function : str
        The function it is in. ``<file>`` for what runs while the file loads.
    seen : facts.seen.Seen
        The file.

    Returns
    -------
    str
        ``optional`` when the code looks whether it is there, also when it then refuses a request. ``needed`` when it counts on
        it. ``handed`` when it only passes it on. ``written`` when the code sets it.
    """
    inside, around, needed = node, node.parent, False
    while around is not None and around.type in AROUND:
        needed = needed or around.type == "non_null_expression"
        inside, around = around, around.parent
    kind = around.type if around is not None else ""
    if kind in ("assignment_expression", "augmented_assignment_expression") and around.child_by_field_name("left") == inside:
        return "written"
    held = field(around, "name") if kind == "variable_declarator" else text(node)
    if function == "<file>" and re.search(STOPS.format(re.escape(held)), text(seen.root)):
        return "needed"
    if _is_asked(inside, around, kind) or kind == "variable_declarator" and _is_asked_later(held, seen):
        return "optional"
    if kind == "template_substitution":
        about = around.parent.parent
        return "handed" if about.type == "arguments" and TELLS.fullmatch(_call(about)) else "needed"
    plain = kind == "arguments" and re.fullmatch(r"new URL|parseInt|JSON\.parse|Buffer\.from", _call(around))
    return "needed" if needed or plain else "handed"


def _is_asked(inside, around, kind):
    """
    Tell whether the code right around a setting looks whether it is there.

    Parameters
    ----------
    inside : tree_sitter.Node
        The setting.
    around : tree_sitter.Node or None
        What it stands in.
    kind : str
        The type of that.

    Returns
    -------
    bool
        Whether it does.
    """
    if kind == "binary_expression":
        return field(around, "operator") in GUARDS
    if kind in ("ternary_expression", "if_statement", "while_statement"):
        return around.child_by_field_name("condition") == inside
    if kind == "member_expression":
        return any(part.type == "optional_chain" for part in around.children)
    if kind == "arguments":
        return _call(around) in ("Boolean", "String", "expect")
    return kind == "unary_expression"


def _is_asked_later(name, seen):
    """
    Tell whether the code looks at a variable before it uses it.

    Parameters
    ----------
    name : str
        The variable that holds the setting.
    seen : facts.seen.Seen
        The file.

    Returns
    -------
    bool
        Whether it stands in a condition or before a value that replaces it.
    """
    name = re.escape(name)
    asked = rf"(if\s*\(|!|&&|\|\||\?\?)\s*{name}\b|\b{name}\s*(\?\?|\|\||&&|\?|[=!]==?)"
    return re.search(asked, text(seen.root)) is not None


def _call(arguments):
    """
    Write what is called.

    Parameters
    ----------
    arguments : tree_sitter.Node
        What a call is given.

    Returns
    -------
    str
        For example ``JSON.parse``, or ``new URL``.
    """
    call = arguments.parent
    if call is None or not given(call):
        return ""
    return ("new " if call.type == "new_expression" else "") + (dotted(called(call)) if called(call) is not None else "")
