"""The routes that code sets up one by one, with Express or Hono."""

import re

from ..facts.seen import Clue
from ..facts.syntax import called, dotted, given, text, unquoted, unwrapped
from ..facts.variables import FUNCTIONS
from .runs import runs

MAKERS = {"express", "Router", "Hono", "OpenAPIHono", "PromiseRouter"}
"""What makes a router, by the last part of its name."""

TYPES = {"Express", "Application", "Router", "IRouter", "Hono", "OpenAPIHono"}
"""The types of a router that a function is given."""

LIBRARIES = re.compile(rb"""['"](express|express-promise-router|hono|hono/[\w-]+|@hono/[\w-]+)['"]""")

VERBS = {"get", "head", "post", "put", "patch", "delete", "options", "all"}

JOINS = {"use", "route", "mount"}

ADDS = re.compile(rb"\.(get|head|post|put|patch|delete|options|all|on|use|route|mount)\(")


def look_at_routers(seen):
    """
    Note the routers in a file, the routes on them, and which router is put on which.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        ``router``: one is made, or handed to a function, as its parameter number ``given``. ``route``: ``method`` and ``path``,
        on a router, with ``before``, how many of the names run before the handler. ``mount``: other routers are put on this one
        at a ``path``. ``pass``: the router is handed to a function, as its argument number ``place``. A router is ``on``,
        its name in this file, or the first of the names when it comes from another one.
    """
    # A file may add routes to a router it imports, and then it needn't name the library.
    if not LIBRARIES.search(seen.root.text) and not ADDS.search(seen.root.text):
        return
    file = _File(seen)
    yield from file.routers()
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
    """

    def __init__(self, seen):
        self.seen = seen
        self.functions = {node.id: name for name, node in seen.functions}
        self.known = {}
        if LIBRARIES.search(seen.root.text):
            self._find_made()
            self._find_given()

    def routers(self):
        """
        List the routers that the file makes or is given.

        Yields
        ------
        facts.seen.Clue
            One each, as `look_at_routers` says. ``returned`` when the function around it gives it back, and
            ``base``, the path that all of its own start with.
        """
        for key, (function, node, extra) in self.known.items():
            yield Clue(function, None, {"is": "router", "on": key, **extra}, [node.start_point.row + 1])

    def _find_made(self):
        """Find the calls that make a router, and name each for what holds it."""
        for function, listed in self.seen.calls.items():
            for _, call in listed:
                if dotted(called(call)).rpartition(".")[2] not in MAKERS or dotted(called(call)) == "express.express":
                    continue
                held, base = call, {}
                while held.parent is not None and (_is_chained(held) or unwrapped(held.parent) == unwrapped(held)):
                    held = held.parent
                    if held.type == "call_expression" and dotted(called(held)).endswith(".basePath") and given(held):
                        base = {"base": "".join(_strings(given(held)[0]) or "")}
                around = held.parent
                scope = "" if function == "<file>" else f"{function}/"
                if around.type == "variable_declarator" and around.child_by_field_name("name").type == "identifier":
                    name = text(around.child_by_field_name("name"))
                    extra = {"returned": True, **base} if scope and self._gives_back(around, name) else base
                    self.known[scope + name] = (function, call, extra)
                elif around.type == "export_statement":
                    self.known["default"] = (function, call, base)
                elif around.type == "return_statement" or around.type == "arrow_function":
                    self.known[f"{scope}<return>"] = (function, call, {"returned": True, **base})

    @staticmethod
    def _gives_back(node, name):
        """
        Tell whether the function around a variable returns it.

        Parameters
        ----------
        node : tree_sitter.Node
            Where the variable is made.
        name : str
            Its name.

        Returns
        -------
        bool
            Whether a ``return`` in the same block does.
        """
        while node is not None and node.type != "statement_block":
            node = node.parent
        last = [part for part in node.named_children if part.type == "return_statement"] if node is not None else []
        return any(part.named_children and text(unwrapped(part.named_children[0])) == name for part in last)

    def _find_given(self):
        """Find the parameters whose type says that they are a router."""
        for function, node in self.seen.functions:
            listed = node.child_by_field_name("parameters") if node.type in FUNCTIONS else None
            for number, part in enumerate(listed.named_children if listed is not None else ()):
                kind, name = part.child_by_field_name("type"), part.child_by_field_name("pattern")
                if kind is None or name is None or name.type != "identifier":
                    continue
                words = re.split(r"[<\s]", text(kind).lstrip(": "))[0]
                if words.rpartition(".")[2] in TYPES:
                    self.known[f"{function}/{text(name)}"] = (function, part, {"given": number})

    def _which(self, node):
        """
        Say which router a value is.

        Parameters
        ----------
        node : tree_sitter.Node
            The value.

        Returns
        -------
        dict or None
            ``on`` for a router of this file, ``name`` for a name from another file. None when it is neither.
        """
        node = unwrapped(node)
        while node.type == "call_expression" and unwrapped(called(node)).type == "member_expression":  # app.use(a).get(…)
            what = unwrapped(called(node))
            if dotted(what).rpartition(".")[2] in MAKERS:
                break
            node = unwrapped(what.child_by_field_name("object"))
        if node.type in ("call_expression", "new_expression"):
            return next(({"on": key} for key, (_, made, _) in self.known.items() if made == node), None)
        if node.type != "identifier":
            return None
        home = self.seen.variables.home(node)
        if home is None:
            return {"name": text(node)}
        key = text(node) if home == "<file>" else f"{self.functions.get(home)}/{text(node)}"
        if key in self.known:
            return {"on": key}
        return {"name": text(node)} if home == "<file>" else None  # const app = createApp()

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
            As `look_at_routers` says.
        """
        what, handed = unwrapped(called(call)), given(call)
        if call.type != "call_expression" or what is None or not handed:
            return
        lines = [call.start_point.row + 1]
        verb = dotted(what).rpartition(".")[2] if what.type == "member_expression" else ""
        if verb in VERBS or verb in JOINS or verb == "on":
            lines = [what.child_by_field_name("property").start_point.row + 1]
            on = self._which(what.child_by_field_name("object"))
            if on is not None:
                yield from self._on_router(function, on, verb, call, lines)
            return
        for place, part in enumerate(handed):
            on = self._which(part) if part.type == "identifier" and self.known else None
            if on and "on" in on and what.type == "identifier":
                yield Clue(function, None, {"is": "pass", "place": place, **on}, lines, [{"name": text(what)}])

    def _on_router(self, function, on, verb, call, lines):
        """
        Read a call of a router's own function.

        Parameters
        ----------
        function : str
            The function it is in.
        on : dict
            The router, as `_which` gives it.
        verb : str
            Which of its functions.
        call : tree_sitter.Node
            The call.
        lines : list of int
            Where the word is.

        Yields
        ------
        facts.seen.Clue
            As `look_at_routers` says.
        """
        handed = given(call)
        chained = self._route_path(unwrapped(called(call)).child_by_field_name("object"))
        methods = [verb]
        if verb == "on":  # app.on(["GET", "POST"], "/auth/*", …)
            methods, handed = [method.lower() for method in _strings(handed[0]) or []], handed[1:]
            if not methods or not handed:
                return
        paths = chained if chained is not None else _strings(handed[0])
        rest = handed if chained is not None or paths is None else handed[1:]
        start, names = {"on": on["on"]} if "on" in on else {}, [on] if "name" in on else []
        if verb in JOINS:
            for path in paths or [""]:
                data = {"is": "mount", "path": path, **start}
                found = [name for part in rest for name in self._routers_in(part)]
                if found:
                    yield Clue(function, None, data, lines, [*names, *found])
            return
        if not paths or not rest or (names and not paths[0].startswith(("/", "*"))):
            return  # app.get("env") reads a setting, and cache.get("key", …) is no route
        before = [name for part in rest[:-1] for name in runs(part, self.functions)]
        handler = runs(rest[-1], self.functions)
        for path in paths:
            for method in methods:
                data = {"is": "route", "method": method.upper(), "path": path, "before": len(before), **start}
                yield Clue(function, None, data, lines, [*names, *before, *handler])

    def _routers_in(self, part):
        """
        List what may be a router in what ``use`` is given.

        Parameters
        ----------
        part : tree_sitter.Node
            One argument.

        Returns
        -------
        list of dict
            ``here`` for one of this file, or ``name`` to follow.
        """
        found = self._which(part)
        if found is not None:
            return [{"here": found["on"]} if "on" in found else found]
        made_by = called(part) if part.type == "call_expression" else None
        names = [*(runs(made_by, self.functions) if made_by is not None else ()), *runs(part, self.functions)]
        return [name for name in names if "name" in name]

    @staticmethod
    def _route_path(node):
        """
        Get the path of ``router.route("/users").get(…).post(…)``.

        Parameters
        ----------
        node : tree_sitter.Node
            What comes before the last call.

        Returns
        -------
        list of str or None
            The path. None when the chain holds no ``route`` with only a path.
        """
        node = unwrapped(node)
        while node.type == "call_expression" and unwrapped(called(node)).type == "member_expression":
            what = unwrapped(called(node))
            word = text(what.child_by_field_name("property"))
            if word == "route" and len(given(node)) == 1:
                return _strings(given(node)[0])
            if word not in VERBS:
                return None
            node = unwrapped(what.child_by_field_name("object"))
        return None


def _is_chained(node):
    """
    Tell whether another call follows on a value, as in ``new Hono().use(…)``.

    Parameters
    ----------
    node : tree_sitter.Node
        The value.

    Returns
    -------
    bool
        Whether it does.
    """
    parent = node.parent
    if parent.type == "member_expression":
        return parent.child_by_field_name("object") == node
    return parent.type == "call_expression" and parent.child_by_field_name("function") == node


def _strings(node):
    """
    Read a path, or a list of them.

    Parameters
    ----------
    node : tree_sitter.Node
        The value.

    Returns
    -------
    list of str or None
        The paths. A part of a template that is only known when the code runs stays as it is written, ``${base}/users``. None
        when it is no text.
    """
    node = unwrapped(node)
    if node.type == "string":
        return [unquoted(node)]
    if node.type == "template_string":
        return [text(node)[1:-1]]
    if node.type == "regex":
        return [text(node)]
    if node.type == "array" and node.named_children:
        found = [_strings(part) for part in node.named_children if part.type != "comment"]
        return [path for paths in found for path in paths] if all(found) else None
    return None
