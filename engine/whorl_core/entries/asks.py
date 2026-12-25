"""Where code asks for a web address."""

import re

from ..facts.seen import Clue
from ..facts.syntax import WRAPPERS, called, dotted, field, given, text, unquoted, unwrapped
from .nest import pairs
from .sends import local

FETCHES = re.compile(r"(^|\.)(?!prefetch)(\$?\w*fetch(er)?|axios|ky|got|useSWR\w*|request)$", re.I)
"""What a call is named that asks for an address. The web method is in its settings, or it is ``GET``."""

VERBS = re.compile(r"(^|\.|[a-z]|_)(get|post|put|patch|delete|del|head)(Json|JSON)?$", re.I)
"""What a call is named that says the web method itself, such as ``axios.post`` and ``httpGet``."""

FUNCTIONS = ("arrow_function", "function_expression", "function")

MADE_OF_TEXT = ("string", "template_string", "binary_expression", *WRAPPERS)
"""What a variable is made of when its text can be read."""

HOLE = "*"
"""What stands in an address for a part that is only known when the code runs."""


NAMED = re.compile(r":\w+|\{\w+\}")
"""A part of an address that a client fills in, as in ``client.GET("/users/{id}")``."""


def look_at_asks(seen, texts):
    """
    Note the calls that ask for a web address.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.
    texts : texts.Texts
        Reads the constants in it.

    Yields
    ------
    facts.seen.Clue
        ``ask``: the ``call`` asks for a ``path``, without what comes after a ``?``. ``method`` is None when it isn't known. ``from``
        is what stands before the path: empty, a host such as ``https://api.acme.com``, or ``*`` for one that isn't known. Then
        ``base`` is the constant that has it, if the code names one.
    """
    for function, listed in seen.calls.items():
        for _, call in listed:
            name, handed = dotted(called(call)), given(call)
            verb = VERBS.search(name)
            if call.type != "call_expression" or not handed or not (verb or FETCHES.search(name)):
                continue
            if verb and unwrapped(handed[-1]).type in FUNCTIONS:  # app.get("/users", (req, res) => …) answers, and doesn't ask
                continue
            first, settings = unwrapped(handed[0]), handed[1:2]
            if first.type == "object":  # axios({ url, method })
                first, settings = pairs(first).get("url"), [first]
            address = _address(first) if first is not None else None
            found = address and _split(address)
            if found:
                method = {"DEL": "DELETE"}.get(verb[2].upper(), verb[2].upper()) if verb else _method(settings)
                data = {"is": "ask", "call": name, "method": method, "from": found[0], "path": found[1]}
                if found[0] == HOLE and (base := _base(first)) is not None:
                    data["base"] = texts.said(base)
                yield Clue(function, None, data, [call.start_point.row + 1])


def _base(node):
    """
    Find the constant that an address starts with.

    Parameters
    ----------
    node : tree_sitter.Node
        The address, such as ``${API_URL}/users``.

    Returns
    -------
    tree_sitter.Node or None
        Where its name stands.
    """
    node = unwrapped(node)
    if node.type == "binary_expression":
        return _base(node.child_by_field_name("left"))
    if node.type == "template_string" and node.named_children and node.named_children[0].type == "template_substitution":
        return _base(node.named_children[0].named_children[0])
    made = local(node) if node.type == "identifier" else None
    if made is not None and made.type in MADE_OF_TEXT:
        return _base(made)
    return node if node.type in ("identifier", "member_expression") else None


def _address(node, depth=0):
    """
    Read an address.

    Parameters
    ----------
    node : tree_sitter.Node
        Where it stands.
    depth : int, optional
        How many variables led here.

    Returns
    -------
    str
        The text, with `HOLE` for each part that is only known when the code runs.
    """
    node = unwrapped(node)
    if node.type == "string":
        return unquoted(node)
    if node.type == "template_string":
        code, at, said = node.text, 1, []
        for part in node.named_children:
            if part.type == "template_substitution":
                start = part.start_byte - node.start_byte
                inside = _address(part.named_children[0], depth) if part.named_children else HOLE
                said += [code[at:start].decode("utf-8", "replace"), inside]
                at = part.end_byte - node.start_byte
        return "".join([*said, code[at:-1].decode("utf-8", "replace")])
    if node.type == "binary_expression" and field(node, "operator") == "+":
        return _address(node.child_by_field_name("left"), depth) + _address(node.child_by_field_name("right"), depth)
    if node.type == "identifier" and depth < 3:
        made = local(node)
        if made is not None and made.type in MADE_OF_TEXT:
            return _address(made, depth + 1)
    return HOLE


def _split(address):
    """
    Take an address apart.

    Parameters
    ----------
    address : str
        As `_address` gives it.

    Returns
    -------
    tuple of (str, str) or None
        What stands before the path, and the path. None when it has no part that is known.
    """
    address = re.split(r"[?#]", address)[0]
    host = re.match(r"https?://[^/]*", address)
    before = host[0] if host else HOLE if address.startswith(HOLE + "/") else ""
    path = address[len(before) :]
    parts = [HOLE if NAMED.fullmatch(part) else part for part in path.split("/") if part]
    if not path.startswith("/") or not any(HOLE not in part for part in parts):
        return None
    last = parts[-1].removesuffix(HOLE)
    if last and HOLE not in last:  # what is put right behind the last part is mostly a query: `/users${query}`
        parts[-1] = last
    return before, "/" + "/".join(HOLE if HOLE in part else part for part in parts)


def _method(settings):
    """
    Read the web method from what ``fetch`` is given.

    Parameters
    ----------
    settings : list of tree_sitter.Node
        The settings, or nothing.

    Returns
    -------
    str or None
        The method. None when the code decides it while it runs.
    """
    if not settings or unwrapped(settings[0]).type != "object":
        return "GET" if not settings else None
    asked = pairs(unwrapped(settings[0])).get("method")
    if asked is not None:
        asked = unwrapped(asked)
        return unquoted(asked).upper() if asked.type == "string" else None
    inside = unwrapped(settings[0]).named_children
    unknown = any(part.type == "spread_element" or text(part) == "method" for part in inside)
    return None if unknown else "GET"
