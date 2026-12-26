"""The routes of Django: its lists of paths, and the views of Django REST framework."""

import re

from ...facts.python.syntax import dotted
from ...facts.seen import Clue
from ...facts.syntax import text
from ..paths import joined
from .values import given, plain

PATHS = {"path", "re_path", "url"}
"""What makes a route in a list of them."""

LIST = "urlpatterns"
"""The list that Django reads in a file."""

VERBS = ("get", "post", "put", "patch", "delete", "head", "options")
"""The methods of a view that is a class, each named for the web method it answers."""

ACTIONS = {"list": ("GET", ""), "create": ("POST", ""), "retrieve": ("GET", "{id}"), "update": ("PUT", "{id}"),
           "partial_update": ("PATCH", "{id}"), "destroy": ("DELETE", "{id}")}  # fmt: skip
"""The methods of a view set of Django REST framework, with the web method and the end of the path that each answers."""

VIEW = re.compile(r"[\w.]*View\w*")
"""How a class of views is called, which tells ``router.register`` from the many others."""

NAMED = re.compile(r"\(\?P<(\w+)>")
"""A part of a pattern that the view gets by name."""


def look_at_django(seen, values):
    """
    Note the lists of paths in a file, what is in them, and which list is put in which.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.
    values : values.Values
        Reads the texts in it.

    Yields
    ------
    facts.seen.Clue
        ``router``, ``route`` and ``mount``, as `entries.routers.look_at_routers` says, with a list in the place of a router.
        ``view``: a class answers at a ``path``. ``answers`` has the web method and the end of the path for each of the names.
    """
    code = seen.root.text
    if LIST.encode() not in code and b".register(" not in code:
        return
    lists = set()
    for function, listed in seen.calls.items():
        for _, call in listed:
            name, (placed, named) = dotted(call.child_by_field_name("function")), given(call)
            line = [call.start_point.row + 1]
            if name.rpartition(".")[2] in PATHS and placed and (on := _list_around(call)):
                lists.add(on)
                view = placed[1] if len(placed) > 1 else named.get("view")
                if view is not None:
                    yield from _path(function, on, _starts(call, values), view, line)
            elif name.endswith(".register") and len(placed) > 1 and _is_text(placed[0]) and VIEW.fullmatch(dotted(placed[1])):
                router = name.rpartition(".")[0]
                data = {"is": "view", "path": _readable(values.read(placed[0], function)), "answers": list(ACTIONS.values())}
                lists.add(router)
                yield Clue(function, None, {**data, "on": router}, line, [{"name": f"{dotted(placed[1])}.{action}"} for action in ACTIONS])
    for part in _all_urls(seen.root):
        if on := _list_around(part):  # urlpatterns = router.urls
            lists.add(on)
            yield Clue("<file>", None, {"is": "mount", "path": "", "on": on}, [part.start_point.row + 1], [_inner(part)])
    for on in sorted(lists):
        yield Clue("<file>", None, {"is": "router", "on": on}, [1])


def _path(function, on, start, view, line):
    """
    Read one entry of a list of paths.

    Parameters
    ----------
    function : str
        The function it is in.
    on : str
        The list.
    start : str
        The path.
    view : tree_sitter.Node
        What answers there.
    line : list of int
        Its line.

    Yields
    ------
    facts.seen.Clue
        As `look_at_django` says. None for a list that stands right there, whose own paths are read one by one.
    """
    while view.type == "call":  # csrf_exempt(login_required(orders))
        name, (placed, _) = dotted(view.child_by_field_name("function")), given(view)
        if name.rpartition(".")[2] == "include" and placed:
            other = placed[0].named_children[0] if placed[0].type == "tuple" and placed[0].named_children else placed[0]
            leads = {"name": LIST, "from": f"py:{plain(other)}"} if plain(other) else _inner(other)
            if leads is not None:
                yield Clue(function, None, {"is": "mount", "path": start, "on": on}, line, [leads])
            return
        if name.endswith(".as_view"):
            owner = name.removesuffix(".as_view")
            answers = {verb: (verb.upper(), "") for verb in VERBS}
            if placed and placed[0].type == "dictionary":  # as_view({"get": "list"})
                pairs = [(plain(pair.child_by_field_name("value")), plain(pair.child_by_field_name("key")))
                         for pair in placed[0].named_children if pair.type == "pair"]  # fmt: skip
                answers = {action: (verb.upper(), "") for action, verb in pairs if action and verb}
            if "?" not in owner:
                data = {"is": "view", "path": start, "answers": list(answers.values()), "on": on}
                yield Clue(function, None, data, line, [{"name": f"{owner}.{action}"} for action in answers])
            return
        if not placed:
            break
        view = placed[0]
    if view.type in ("identifier", "attribute") and "?" not in dotted(view):
        if dotted(view).endswith(".urls"):
            yield Clue(function, None, {"is": "mount", "path": start, "on": on}, line, [_inner(view)])
        else:
            data = {"is": "route", "method": "ALL", "path": start, "before": 0, "on": on}
            yield Clue(function, None, data, line, [{"name": dotted(view)}])


def _inner(node):
    """
    Name the list of paths that some code stands for.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    dict or None
        A name to follow: the router for ``router.urls``. None when the code makes the list right there.
    """
    if node.type not in ("identifier", "attribute") or "?" in dotted(node):
        return None
    return {"name": dotted(node).removesuffix(".urls")}


def _list_around(node):
    """
    Find the list of paths that some code is in.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.

    Returns
    -------
    str or None
        Its name. None inside a function, and when it isn't kept.
    """
    while node.parent is not None and node.type != "function_definition":
        node = node.parent
        if node.type in ("assignment", "augmented_assignment"):
            left = node.child_by_field_name("left")
            return text(left) if left.type == "identifier" else None
    return None


def _all_urls(root):
    """
    Find every ``router.urls`` that stands right in a list or after a ``=``.

    Parameters
    ----------
    root : tree_sitter.Node
        The top of the file.

    Returns
    -------
    list of tree_sitter.Node
        Each.
    """
    found, waiting = [], [root] if b".urls" in root.text else []
    while waiting:
        node = waiting.pop()
        if node.type == "attribute" and text(node.child_by_field_name("attribute")) == "urls" and "?" not in dotted(node):
            found.append(node)
        elif node.type in ("module", "expression_statement", "assignment", "augmented_assignment", "binary_operator", "list", "list_splat",
                           "if_statement", "block"):  # fmt: skip
            waiting += node.named_children
    return found


def _starts(call, values):
    """
    Put a path together with those of the lists around it that stand right there.

    Parameters
    ----------
    call : tree_sitter.Node
        The innermost ``path(…)``.
    values : values.Values
        Reads the texts in it.

    Returns
    -------
    str
        The path.
    """
    parts, node = [], call
    while node is not None:
        if node.type == "call" and dotted(node.child_by_field_name("function")).rpartition(".")[2] in PATHS and given(node)[0]:
            parts.insert(0, _readable(values.read(given(node)[0][0])))
        node = node.parent
    return joined(*parts)


def _is_text(node):
    """
    Tell whether a value is written as a text.

    Parameters
    ----------
    node : tree_sitter.Node
        The value.

    Returns
    -------
    bool
        Whether it is.
    """
    return node.type in ("string", "concatenated_string")


def _readable(pattern):
    r"""
    Write a pattern as a path.

    Parameters
    ----------
    pattern : str
        A path of Django, or a pattern such as ``^orders/(?P<id>\d+)/$``.

    Returns
    -------
    str
        ``orders/<id>/`` for that one.
    """
    if not pattern.startswith("^") and not pattern.endswith("$") and "(?" not in pattern:
        return pattern
    pattern, found, at = pattern.removeprefix("^").removesuffix("$"), "", 0
    while at < len(pattern):
        named = NAMED.match(pattern, at)
        if named is None:
            found += pattern[at] if pattern[at] != "\\" else ""
            at += 1
            continue
        depth, at = 1, named.end()
        while at < len(pattern) and depth:
            depth += {"(": 1, ")": -1}.get(pattern[at], 0)
            at += 2 if pattern[at] == "\\" else 1
        found += f"<{named[1]}>"
    return found
