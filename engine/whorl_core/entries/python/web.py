"""The routes that a decorator or a call sets up: FastAPI, Flask, and others that work like them."""

import re

from ...facts.python.syntax import dotted
from ...facts.seen import Clue
from ...facts.syntax import text
from .values import decorators, given, plain

MAKERS = re.compile(r"(\w*APIRouter|FastAPI|Flask|Quart|\w*Blueprint|NinjaAPI|Router|Starlette|Sanic)$")
"""What makes an app or a router, by the last part of its name."""

VERBS = {"get", "head", "post", "put", "patch", "delete", "options", "trace"}

ROUTES = {"route", "api_route", "websocket", "websocket_route"}
"""What else sets up a route, with its methods in ``methods``."""

JOINS = {"include_router", "register_blueprint", "add_router", "mount"}
"""What puts one router on another."""

ADDS = {"add_api_route", "add_url_rule"}
"""What sets up a route with a call of its own."""

SETS_UP = re.compile(rb"\.(get|head|post|put|patch|delete|options|trace|route|api_route|websocket|include_router|register_blueprint"
                     rb"|add_router|mount|add_api_route|add_url_rule)\(")  # fmt: skip


def look_at_web(seen, values):
    """
    Note the routers in a file, the routes on them, and which router is put on which.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.
    values : values.Values
        Reads the texts in it.

    Yields
    ------
    facts.seen.Clue
        ``router``, ``route`` and ``mount``, as `entries.routers.look_at_routers` says. A ``mount`` with ``instead`` has a path that
        takes the place of the router's own.
    """
    file = _File(seen, values)
    for key, (function, line, extra) in file.known.items():
        yield Clue(function, None, {"is": "router", "on": key, **extra}, [line])
    if not SETS_UP.search(seen.root.text):
        return
    for function, node in seen.functions:
        for above in decorators(node) if node.type == "function_definition" else ():
            if above.type == "call":
                yield from file.route(function, above)
    for function, listed in seen.calls.items():
        for _, call in listed:
            yield from file.call(function, call)


class _File:
    """
    The routers of one file.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.
    values : values.Values
        Reads the texts in it.

    Attributes
    ----------
    known : dict of str to tuple of (str, int, dict)
        Each router by its name, with the function around it in front: where it is made, the line, and more about it.
    """

    def __init__(self, seen, values):
        self.values, self.known = values, {}
        for function, listed in seen.calls.items():
            for _, call in listed:
                around, made = call.parent, dotted(call.child_by_field_name("function"))
                if not MAKERS.search(made) or around.type not in ("assignment", "return_statement"):
                    continue
                left = around.child_by_field_name("left")
                if around.type == "assignment" and left.type != "identifier":
                    continue
                name = text(left) if left is not None else "<return>"
                extra, (_, named) = {}, given(call)
                start = named.get("prefix") or named.get("url_prefix")
                if start is not None and start.type != "none":
                    extra["base"] = values.read(start, function)
                if left is None or function != "<file>" and _gives_back(around, name):
                    extra["returned"] = True
                key = name if function == "<file>" else f"{function}/{name}"
                self.known[key] = function, call.start_point.row + 1, extra

    def _which(self, function, name):
        """
        Say which router a name is.

        Parameters
        ----------
        function : str
            The function it is used in.
        name : str
            The name, with the parts after it.

        Returns
        -------
        dict or None
            ``on`` for a router of this file, ``name`` for a name to follow. None when it is neither.
        """
        if "?" in name or name.startswith("this"):
            return None
        scope = "" if function == "<file>" else function
        while scope:
            if f"{scope}/{name}" in self.known:
                return {"on": f"{scope}/{name}"}
            scope = scope.rpartition("/")[0]
        return {"on": name} if name in self.known else {"name": name}

    def route(self, function, above):
        """
        Read what stands above a function.

        Parameters
        ----------
        function : str
            The function.
        above : tree_sitter.Node
            The call after the ``@``.

        Yields
        ------
        facts.seen.Clue
            A ``route`` for each of its methods, when it sets up any.
        """
        router, _, how = dotted(above.child_by_field_name("function")).rpartition(".")
        around = function.rpartition("/")[0] or "<file>"
        placed, named = given(above)
        path = placed[0] if placed else named.get("path") or named.get("rule")
        if path is None or (how not in VERBS and how not in ROUTES) or (on := self._which(around, router)) is None:
            return
        methods = [how.upper()] if how in VERBS else self._methods(named.get("methods"), "ANY" if "websocket" in how else "GET")
        yield from self._routes(around, on, methods, path, {"here": function}, above)

    def _routes(self, function, on, methods, path, runs, node):
        """
        Note the routes that one piece of code sets up.

        Parameters
        ----------
        function : str
            The function it is in.
        on : dict
            As `_which` returns it.
        methods : list of str
            The web methods.
        path : tree_sitter.Node
            Where the path stands.
        runs : dict
            The handler, as a name to follow.
        node : tree_sitter.Node
            The code.

        Yields
        ------
        facts.seen.Clue
            A ``route`` for each method.
        """
        names = [on, runs] if "name" in on else [runs]
        for method in methods:
            data = {"is": "route", "method": method, "path": self.values.read(path, function), "before": 0}
            yield Clue(function, None, data | ({} if "name" in on else on), [node.start_point.row + 1], names)

    @staticmethod
    def _methods(node, usual):
        """
        Read ``methods=["GET", "POST"]``.

        Parameters
        ----------
        node : tree_sitter.Node or None
            The list.
        usual : str
            The method when there is no list.

        Returns
        -------
        list of str
            The methods. ``ANY`` when only the code's run can tell.
        """
        if node is None:
            return [usual]
        found = [plain(part) for part in node.named_children if part.type != "comment"]
        return [method.upper() for method in found] if found and all(found) else ["ANY"]

    def call(self, function, call):
        """
        Read what one call does with a router.

        Parameters
        ----------
        function : str
            The function it is in.
        call : tree_sitter.Node
            The call.

        Yields
        ------
        facts.seen.Clue
            A ``mount``, or the routes it sets up.
        """
        router, _, how = dotted(call.child_by_field_name("function")).rpartition(".")
        if (how not in JOINS and how not in ADDS) or (on := self._which(function, router)) is None:
            return
        placed, named = given(call)
        if how in ADDS:
            runs = named.get("view_func") or named.get("endpoint") or (placed[-1] if len(placed) > 1 else None)
            path = placed[0] if placed else named.get("path") or named.get("rule")
            if path is not None and runs is not None and "?" not in dotted(runs):
                yield from self._routes(function, on, self._methods(named.get("methods"), "GET"), path, {"name": dotted(runs)}, call)
            return
        start = named.get("prefix") or named.get("url_prefix")
        if how in ("mount", "add_router") and len(placed) > 1:
            start, placed = placed[0], placed[1:]
        other = placed[0] if placed else named.get("router") or named.get("blueprint") or named.get("app")
        which = None if other is None else self._which(function, dotted(other))
        if which is None:
            return
        data = {"is": "mount", "path": self.values.read(start, function) if start is not None and start.type != "none" else ""}
        if how == "register_blueprint" and start is not None:
            data["instead"] = True
        names = [on] if "name" in on else []
        names.append({"here": which["on"]} if "on" in which else which)
        yield Clue(function, None, data | ({} if "name" in on else on), [call.start_point.row + 1], names)


def _gives_back(node, name):
    """
    Tell whether the function around some code returns a variable.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.
    name : str
        The variable.

    Returns
    -------
    bool
        Whether a ``return`` at the end of the same block does.
    """
    while node is not None and node.type != "block":
        node = node.parent
    last = [part for part in node.named_children if part.type == "return_statement"] if node is not None else []
    return any(part.named_children and text(part.named_children[0]) == name for part in last)
