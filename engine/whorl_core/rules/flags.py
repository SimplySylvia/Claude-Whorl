"""What the rules about true/false flags have in common: which flags belong together, and where they are set and read."""

from typing import NamedTuple

from ..facts.syntax import given, text, unwrapped
from ..facts.variables import FUNCTIONS
from .slow import chain

JOINS = ("&&", "||")
"""What puts two conditions together."""

LITERALS = {"true": True, "false": False}
"""How a flag's two values are written."""


class Site(NamedTuple):
    """
    One run of code that sets flags, with nothing between that may leave or be left out.

    Attributes
    ----------
    values : dict of str to bool
        What it sets each flag to.
    lines : dict of str to int
        The line that does.
    around : tree_sitter.Node
        The innermost function it is in.
    """

    values: dict
    lines: dict
    around: object


class Group(NamedTuple):
    """
    The flags of one component or one class.

    Attributes
    ----------
    owner : tree_sitter.Node
        The component's function, or the class.
    flags : list of str
        Their names, in the order of the code.
    sites : list of Site
        Where they are set, in the order of the code. A lone flag has a site too.
    reads : list of tuple of (list of str, int)
        The flags that one condition reads together, two or more, and its line.
    asks : list of tuple of (str, int)
        The flag that a condition reads by itself, and its line.
    """

    owner: object
    flags: list
    sites: list
    reads: list
    asks: list


def groups(seen):
    """
    List the flags of each component and each class of a file.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.

    Returns
    -------
    list of Group
        Those with two flags or more, in the order of the code.
    """
    owners = {}
    for node in _walk(seen.root):
        if node.type == "variable_declarator":
            pair = _state(node)
            owner = _around(node) if pair else None
            if owner is not None:
                owners.setdefault(owner.id, (owner, {}))[1][pair[1]] = pair[0]
        elif node.type == "public_field_definition":
            if not _is_flag(node.child_by_field_name("value"), node.child_by_field_name("type")):
                continue
            name = text(node.child_by_field_name("name"))
            owner = node.parent.parent
            owners.setdefault(owner.id, (owner, {}))[1][f"this.{name}"] = name
    return [_group(owner, setters) for owner, setters in owners.values() if len(setters) > 1]


def _state(node):
    """
    Read ``const [open, setOpen] = useState(false)``.

    Parameters
    ----------
    node : tree_sitter.Node
        A part of a declaration.

    Returns
    -------
    tuple of (str, str) or None
        The flag and what sets it. None when it is something else, or doesn't hold true or false.
    """
    pattern, value = node.child_by_field_name("name"), unwrapped(node.child_by_field_name("value"))
    if pattern.type != "array_pattern" or value is None or value.type != "call_expression" or chain(value)[-1] != "useState":
        return None
    names, start = pattern.named_children, given(value)
    if [name.type for name in names] != ["identifier", "identifier"]:
        return None
    if not _is_flag(start[0] if start else None, value.child_by_field_name("type_arguments")):
        return None
    return text(names[0]), text(names[1])


def _is_flag(value, stated):
    """
    Tell whether something holds true or false.

    Parameters
    ----------
    value : tree_sitter.Node or None
        What it starts as.
    stated : tree_sitter.Node or None
        The type that is written for it.

    Returns
    -------
    bool
        Whether it does.
    """
    if stated is not None:
        return text(stated).strip("<>: ") == "boolean"
    return value is not None and text(unwrapped(value)) in LITERALS


def _group(owner, setters):
    """
    Find where the flags of one owner are set and read.

    Parameters
    ----------
    owner : tree_sitter.Node
        The component's function, or the class.
    setters : dict of str to str
        Each flag, by what sets it: ``setOpen`` or ``this.open``.

    Returns
    -------
    Group
        The flags.
    """
    sites, reads, asks = [], [], []
    names = {setter if setter.startswith("this.") else flag: flag for setter, flag in setters.items()}
    for node in _walk(owner):
        if node.type in ("statement_block", "switch_case", "switch_default"):
            sites += _sites(node, setters)
        elif node.type == "binary_expression" and _is_whole(node):
            together = _reads(node, names)
            if len(together) > 1:
                reads.append((together, node.start_point.row + 1))
            asks += [(flag, node.start_point.row + 1) for flag in together if len(together) == 1]
        elif node.type in ("if_statement", "ternary_expression"):
            condition = unwrapped(node.child_by_field_name("condition"))
            if condition.type != "binary_expression":  # that one is counted above
                asks += [(flag, node.start_point.row + 1) for flag in _reads(condition, names)]
        change = _change(node, setters)
        if change is None or change[1] is None:
            continue
        if node.parent.type != "expression_statement" and _around(node) is not None:  # onClick={() => setOpen(true)}
            sites.append(Site({change[0]: change[1]}, {change[0]: node.start_point.row + 1}, _around(node)))
    return Group(owner, list(setters.values()), sites, reads, asks)


def _sites(block, setters):
    """
    Find the runs of statements in a block that set flags.

    Parameters
    ----------
    block : tree_sitter.Node
        The block.
    setters : dict of str to str
        Each flag, by what sets it.

    Returns
    -------
    list of Site
        One for each run. A run ends where the code waits, branches or leaves. Any other statement may stand between.
    """
    sites, values, lines = [], {}, {}
    for statement in [*block.named_children, None]:
        plain = statement is not None and statement.type in ("expression_statement", "lexical_declaration", "comment")
        if not plain or any(node.type == "await_expression" for node in _walk(statement, FUNCTIONS)):
            if values:
                sites.append(Site(values, lines, _around(block)))
            values, lines = {}, {}
            continue
        if statement.type == "expression_statement":
            change = _change(statement.named_children[0], setters)
            if change is not None and change[1] is not None:
                values[change[0]], lines[change[0]] = change[1], statement.start_point.row + 1
    return sites


def _change(node, setters):
    """
    Read code that sets a flag.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.
    setters : dict of str to str
        Each flag, by what sets it.

    Returns
    -------
    tuple of (str, bool or None) or None
        The flag and its new value, which is None when it isn't written there. None when the code does something else.
    """
    if node.type == "call_expression":
        flag, handed = setters.get(text(node.child_by_field_name("function"))), given(node)
        value = handed[0] if len(handed) == 1 else None
    elif node.type == "assignment_expression":
        flag, value = setters.get(text(node.child_by_field_name("left"))), node.child_by_field_name("right")
    else:
        return None
    return None if flag is None else (flag, None if value is None else LITERALS.get(text(unwrapped(value))))


def _reads(condition, names):
    """
    List the flags that a condition reads.

    Parameters
    ----------
    condition : tree_sitter.Node
        The whole condition.
    names : dict of str to str
        Each flag, by how it is read.

    Returns
    -------
    list of str
        Each once, in the order of the code. A flag inside a call or a comparison doesn't count.
    """
    found, waiting = [], [condition]
    while waiting:
        node = waiting.pop()
        if node.type in ("parenthesized_expression", "unary_expression"):
            waiting.extend(node.named_children)
        elif node.type == "binary_expression" and text(node.child_by_field_name("operator")) in JOINS:
            waiting += [node.child_by_field_name("right"), node.child_by_field_name("left")]
        elif text(node) in names and names[text(node)] not in found:
            found.append(names[text(node)])
    return found


def _is_whole(node):
    """
    Tell whether conditions joined together are all of the condition, and not a part of a longer one.

    Parameters
    ----------
    node : tree_sitter.Node
        Two values with an operator between.

    Returns
    -------
    bool
        Whether they are.
    """
    if text(node.child_by_field_name("operator")) not in JOINS:
        return False
    around = node.parent
    while around.type in ("parenthesized_expression", "unary_expression"):
        around = around.parent
    return around.type != "binary_expression" or text(around.child_by_field_name("operator")) not in JOINS


def _around(node):
    """
    Find the function that some code is in.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    tree_sitter.Node or None
        The innermost function. None at the top of the file.
    """
    node = node.parent
    while node is not None and node.type not in FUNCTIONS:
        node = node.parent
    return node


def _walk(node, stops=frozenset()):
    """
    Go through some code.

    Parameters
    ----------
    node : tree_sitter.Node
        Where to start.
    stops : collections.abc.Set of str, optional
        Kinds of code not to go into.

    Yields
    ------
    tree_sitter.Node
        Each part, in the order of the code.
    """
    waiting = [node]
    while waiting:
        node = waiting.pop()
        yield node
        if node.type not in stops:
            waiting.extend(reversed(node.named_children))
