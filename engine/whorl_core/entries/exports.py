"""The routes of Next.js: what a file exports, and the web path that the file's own path stands for."""

import re

from ..facts.modules import read_export
from ..facts.seen import Clue
from ..facts.syntax import field, given, unwrapped
from .runs import runs

METHODS = ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS")

ROUTE_FILE = re.compile(r"(?:src/)?app/(?:(.*)/)?route\.tsx?")
"""A route of the app folder, from the package's own folder."""

API_FILE = re.compile(r"(?:src/)?pages/(api(?:/.*)?)\.tsx?")
"""A route of the older pages folder."""


def look_at_exports(seen):
    """
    Note what a file exports under the names Next.js looks for.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        ``as``, the exported name: a web method or ``default``. Or ``*``, with a name for each web method, when the file passes
        on all of another. When the default is made from an object with a handler for each
        web method, there is one for each, with ``method``.
    """
    functions = {node.id: name for name, node in seen.functions}
    for part in seen.root.named_children:
        if part.type != "export_statement":
            continue
        exports, passed_on = {}, []
        read_export(part, exports, passed_on)
        lines = [part.start_point.row + 1]
        for name, local in exports.items():
            if name in METHODS:
                yield Clue("<file>", None, {"is": "export", "as": name}, lines, [{"name": local}])
            elif name == "default":
                yield from _default(part, local, functions, lines)
        for item in [one for one in passed_on if one["name"] == "*" and one["as"] == "*"]:
            names = [{"name": method, "from": item["from"]} for method in METHODS]
            yield Clue("<file>", None, {"is": "export", "as": "*"}, lines, names)
        for item in passed_on:
            if item["as"] in (*METHODS, "default"):
                names = [{"name": item["name"], "from": item["from"]}]
                yield Clue("<file>", None, {"is": "export", "as": item["as"]}, lines, names)


def _default(node, local, functions, lines):
    """
    Note a default export.

    Parameters
    ----------
    node : tree_sitter.Node
        The export statement.
    local : str
        What it exports, by its name here.
    functions : dict of int to str
        Every function's full name in the file, by its node's id.
    lines : list of int
        The lines it is on.

    Yields
    ------
    facts.seen.Clue
        As `look_at_exports` gives them.
    """
    value = unwrapped(node.child_by_field_name("value"))
    if value is None or value.type != "call_expression":
        yield Clue("<file>", None, {"is": "export", "as": "default"}, lines, [{"here": local}, {"name": local}])
        return
    pairs = [pair for part in given(value) if part.type == "object" for pair in part.named_children if pair.type == "pair"]
    by_method = {field(pair, "key"): pair for pair in pairs if field(pair, "key") in METHODS}
    for method, pair in by_method.items():
        names = runs(pair.child_by_field_name("value"), functions)
        yield Clue("<file>", None, {"is": "export", "as": "default", "method": method}, [pair.start_point.row + 1], names)
    if not by_method:
        yield Clue("<file>", None, {"is": "export", "as": "default"}, lines, runs(value, functions))


def next_path(file, packages):
    """
    Work out the web path that Next.js gives a file.

    Parameters
    ----------
    file : str
        The file.
    packages : set of str
        The folders with a ``package.json``. ``""`` is the repo's own.

    Returns
    -------
    str or None
        The path as Next.js writes it, such as ``/api/users/[id]``. None when the file isn't a route.
    bool
        Whether it is in the app folder, which has a function for each web method. The pages folder has one for all.
    """
    folder = file
    while folder:
        folder = folder.rpartition("/")[0]
        if folder in packages:
            break
    inside = file[len(folder) :].lstrip("/")
    if found := ROUTE_FILE.fullmatch(inside):
        # (groups) and @slots are only for the people who write the code. Folders that start with _ are never routes.
        parts = [part for part in (found[1] or "").split("/") if part and part[0] not in "(@"]
        return (None if any(part[0] == "_" for part in parts) else "/" + "/".join(parts)), True
    if found := API_FILE.fullmatch(inside):
        return "/" + found[1].removesuffix("/index"), False
    return None, False
