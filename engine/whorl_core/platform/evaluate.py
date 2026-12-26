"""Work out what the settings of a Terraform file say, as far as the files know it."""

import json
import operator

from .functions import call
from .values import Ref, Unknown, is_known, join, refs

OPERATORS = {
    "==": operator.eq, "!=": operator.ne, "<": operator.lt, ">": operator.gt, "<=": operator.le, ">=": operator.ge,
    "+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv, "%": operator.mod,
}  # fmt: skip
"""What the signs between two values do. ``&&`` and ``||`` are worked out by `_logic`."""

MOST_ITEMS = 200
"""How many items of a list a ``for`` goes through."""


def evaluate(node, scope):
    """
    Work out a value.

    Parameters
    ----------
    node : tree_sitter.Node
        What stands after the ``=``.
    scope : modules.Scope
        Where it stands: it knows what each name means there.

    Returns
    -------
    object
        A str, number, bool, None, list or dict when all of it is known. `Text` or `Unknown` for what isn't.
    """
    if node.type in ("expression", "operation"):
        return _chain(node.children, scope)
    return READERS[node.type](node, scope) if node.type in READERS else Unknown()


def _chain(parts, scope):
    """
    Work out a value and the way into it, as in ``var.settings["web"].port``.

    Parameters
    ----------
    parts : list of tree_sitter.Node
        The value, then each step.
    scope : modules.Scope
        Where it stands.

    Returns
    -------
    object
        What is at the end of the way.
    """
    parts = [part for part in parts if part.is_named and part.type != "comment"]
    if not parts:
        return Unknown()
    steps = [step for part in parts[1:] for step in _steps(part, scope)]
    if parts[0].type == "variable_expr":
        return scope.find(parts[0].text.decode(), steps)
    return follow(evaluate(parts[0], scope), steps)


def _steps(part, scope):
    """
    Read a step of the way.

    Parameters
    ----------
    part : tree_sitter.Node
        The step.
    scope : modules.Scope
        Where it stands.

    Returns
    -------
    list
        A name, a number, or ``...`` for each of many.
    """
    if part.type == "get_attr":
        return [part.named_children[0].text.decode()]
    if part.type == "index":
        inside = part.named_children[0]
        said = evaluate(inside.named_children[0], scope) if inside.named_children else int(inside.text.strip(b". ") or 0)
        return [said]
    if part.type == "splat":
        return [..., *(step for one in part.named_children[0].named_children for step in _steps(one, scope))]
    return []


def follow(value, steps):
    """
    Go into a value.

    Parameters
    ----------
    value : object
        The value.
    steps : list
        The way, from `_steps`.

    Returns
    -------
    object
        What is there. `Unknown` when the value or a step isn't known, with what it is made from.
    """
    for at, step in enumerate(steps):
        if step is ...:
            many = value if isinstance(value, list) else [value]
            return [follow(one, steps[at + 1 :]) for one in many]
        if isinstance(value, Unknown):
            rest = ".".join(str(one) for one in steps[at:] if isinstance(one, (str, int)))
            return Unknown(frozenset(Ref(ref.address, f"{ref.path}.{rest}".strip(".")) for ref in value.refs))
        if isinstance(value, dict) and isinstance(step, (str, int)):
            value = value.get(str(step), Unknown())
        elif isinstance(value, list) and isinstance(step, int) and -len(value) <= step < len(value):
            value = value[step]
        else:
            return Unknown(frozenset(refs([value, step])))
    return value


def _literal(node, _):
    """
    Read a number, a text, ``true``, ``false`` or ``null``.

    Parameters
    ----------
    node : tree_sitter.Node
        Where it is written.
    _ : modules.Scope
        Not needed.

    Returns
    -------
    object
        The value.
    """
    inside = node.named_children[0] if node.type == "literal_value" else node
    said = inside.text.decode("utf-8", "replace")
    if inside.type == "string_lit":
        return _unescaped(said[1:-1])
    if inside.type == "numeric_lit":
        return float(said) if any(sign in said for sign in ".eE") else int(said)
    return {"true": True, "false": False}.get(said)


def _unescaped(said):
    r"""
    Take the backslashes out of a text.

    Parameters
    ----------
    said : str
        The text as it is written.

    Returns
    -------
    str
        The text it stands for, with a line break for ``\n``.
    """
    said = said.replace("$${", "${").replace("%%{", "%{")
    try:
        return json.loads(f'"{said}"', strict=False) if "\\" in said else said
    except ValueError:
        return said


def _template(node, scope):
    """
    Read a text with values in it.

    Parameters
    ----------
    node : tree_sitter.Node
        The text, in quotes or over several lines.
    scope : modules.Scope
        Where it stands.

    Returns
    -------
    object
        A str or a `Text`. A text that is only one value is that value.
    """
    inside = node.named_children[0]
    plain = inside.type == "heredoc_template"
    whole, begins, parts = inside.text, inside.start_byte, []
    ends = None
    for part in inside.named_children:
        if part.type in ("template_literal", "template_interpolation", "template_directive"):
            if ends is not None:  # spaces beside a value are in no part of the tree
                parts.append(whole[ends - begins : part.start_byte - begins].decode("utf-8", "replace"))
            if part.type == "template_literal":
                said = part.text.decode("utf-8", "replace")
                parts.append(said if plain else _unescaped(said))
            else:
                parts.append(evaluate(part.named_children[1], scope) if part.type == "template_interpolation" else Unknown())
        ends = part.end_byte
    return join(parts) if parts else ""


def _collection(node, scope):
    """
    Read a list or a map.

    Parameters
    ----------
    node : tree_sitter.Node
        Where it is written.
    scope : modules.Scope
        Where it stands.

    Returns
    -------
    list or dict
        Its items.
    """
    inside = node.named_children[0]
    if inside.type == "tuple":
        return [evaluate(item, scope) for item in inside.named_children if item.type == "expression"]
    found = {}
    for pair in inside.named_children:
        if pair.type == "object_elem" and len(pair.named_children) > 1:
            name, *_, value = pair.named_children
            found[as_key(_key(name, scope))] = evaluate(value, scope)
    return found


def _key(node, scope):
    """
    Read the name of an item in a map.

    Parameters
    ----------
    node : tree_sitter.Node
        The name: a word, a text, or a value in brackets.
    scope : modules.Scope
        Where it stands.

    Returns
    -------
    object
        The name.
    """
    inside = node.named_children[0]
    if len(node.named_children) == 1 and inside.type == "variable_expr":
        return inside.text.decode()
    return evaluate(node, scope)


def as_key(value):
    """
    Turn a value into one that can name an item of a map.

    Parameters
    ----------
    value : object
        The value.

    Returns
    -------
    str or values.Unknown
        Such as ``8080`` as a str. `Unknown` with what it is made from when some of it isn't known.
    """
    return Unknown(frozenset(refs(value))) if not is_known(value) else value if isinstance(value, str) else str(value)


def _choice(node, scope):
    """
    Work out ``condition ? one : other``.

    Parameters
    ----------
    node : tree_sitter.Node
        The choice.
    scope : modules.Scope
        Where it stands.

    Returns
    -------
    object
        The one that is chosen. Both are options when the condition isn't known.
    """
    asked, *both = [evaluate(part, scope) for part in node.named_children if part.type == "expression"]
    if isinstance(asked, bool):
        return both[0] if asked else both[1]
    options = [option for one in both for option in (one.options or (one,) if isinstance(one, Unknown) else (one,))]
    return Unknown(frozenset(refs(both)), tuple(options))


def _two(node, scope):
    """
    Work out a sign between two values.

    Parameters
    ----------
    node : tree_sitter.Node
        The values and the sign.
    scope : modules.Scope
        Where it stands.

    Returns
    -------
    object
        What it gives.
    """
    at = next(at for at, part in enumerate(node.children) if not part.is_named and part.type not in "()")
    sign = node.children[at].type
    left, right = _chain(node.children[:at], scope), _chain(node.children[at + 1 :], scope)
    if sign in ("&&", "||"):
        return _logic(sign, left, right)
    if is_known(left) and is_known(right):
        try:
            return OPERATORS[sign](left, right)
        except (TypeError, KeyError, ZeroDivisionError):
            return Unknown()
    if sign in ("==", "!=") and None in (left, right) and refs([left, right]):  # what is deployed is there
        return sign == "!="
    return Unknown(frozenset(refs([left, right])))


def _logic(sign, left, right):
    """
    Work out ``&&`` and ``||``.

    Parameters
    ----------
    sign : str
        The sign.
    left : object
        One side.
    right : object
        The other.

    Returns
    -------
    bool or values.Unknown
        One side can decide it alone.
    """
    decides = sign == "||"
    if decides in (left, right):
        return decides
    return not decides if left is right is (not decides) else Unknown(frozenset(refs([left, right])))


def _one(node, scope):
    """
    Work out ``!`` and ``-``.

    Parameters
    ----------
    node : tree_sitter.Node
        The sign and the value.
    scope : modules.Scope
        Where it stands.

    Returns
    -------
    object
        What it gives.
    """
    value = _chain(node.children[1:], scope)
    if node.children[0].type == "!":
        return not value if isinstance(value, bool) else Unknown(frozenset(refs(value)))
    return -value if isinstance(value, (int, float)) else Unknown(frozenset(refs(value)))


def _called(node, scope):
    """
    Work out a function.

    Parameters
    ----------
    node : tree_sitter.Node
        The call.
    scope : modules.Scope
        Where it stands.

    Returns
    -------
    object
        What it gives.
    """
    name, given = node.named_children[0].text.decode(), []
    for part in node.named_children[1].named_children if len(node.named_children) > 1 else ():
        if part.type == "expression":
            given.append(evaluate(part, scope))
        elif part.type == "ellipsis" and given and isinstance(given[-1], list):
            given += given.pop()
    return call(name, given)


def _for(node, scope):
    """
    Work out a list or a map made from another.

    Parameters
    ----------
    node : tree_sitter.Node
        The ``for``.
    scope : modules.Scope
        Where it stands.

    Returns
    -------
    object
        The new list or map. `Unknown` when the old one isn't known.
    """
    inside = node.named_children[0]
    intro = next(part for part in inside.named_children if part.type == "for_intro")
    *names, source = intro.named_children
    names, items = [name.text.decode() for name in names], evaluate(source, scope)
    made = [part for part in inside.named_children if part.type == "expression"]
    condition = next((part.named_children[0] for part in inside.named_children if part.type == "for_cond"), None)
    if not isinstance(items, (list, dict)):
        return Unknown(frozenset(refs([items, *(evaluate(part, scope) for part in made)])))
    found = []
    for key, value in [*(items.items() if isinstance(items, dict) else enumerate(items))][:MOST_ITEMS]:
        here = scope.with_names(dict(zip(names, (key, value) if len(names) > 1 else (value,), strict=False)))
        if condition is None or evaluate(condition, here) is not False:
            found.append([evaluate(part, here) for part in made])
    if len(made) == 1:
        return [one for [one] in found]
    grouped = any(part.type == "ellipsis" for part in inside.named_children)
    if not grouped:
        return {as_key(key): value for key, value in found}
    groups = {}
    for key, value in found:
        groups.setdefault(as_key(key), []).append(value)
    return groups


def _bracketed(node, scope):
    """
    Work out a single name.

    Parameters
    ----------
    node : tree_sitter.Node
        The name.
    scope : modules.Scope
        Where it stands.

    Returns
    -------
    object
        What it means there.
    """
    return scope.find(node.text.decode(), [])


READERS = {
    "literal_value": _literal, "string_lit": _literal, "template_expr": _template, "collection_value": _collection,
    "conditional": _choice,
    "binary_operation": _two, "unary_operation": _one, "function_call": _called, "for_expr": _for, "variable_expr": _bracketed,
}  # fmt: skip
"""What works out each kind of expression."""
