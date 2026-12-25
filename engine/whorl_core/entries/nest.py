"""The routes of NestJS: what stands above its classes and methods, and what is set for the whole app."""

import re

from ..facts.seen import Clue
from ..facts.syntax import called, dotted, field, given, text, unwrapped
from .paths import joined, written

LIBRARY = "@nestjs/"

VERBS = {name: name.upper() for name in ("Get", "Head", "Post", "Put", "Patch", "Delete", "Options")} | {"All": "ANY", "Sse": "GET"}
"""The web method that each of its decorators stands for."""

SETTINGS = ("setGlobalPrefix", "enableVersioning")

WILD = re.compile(r"(\{/\*\w*\}|/\*\w*|/\(\.\*\)|:\w+)")
"""The parts of a path that stand for others: ``{/*rest}``, ``/*rest``, ``/(.*)`` and ``:id``."""


def look_at_nest(seen):
    """
    Note the routes of controllers, and the settings that change every path.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        ``action``: a method that answers ``method`` at each of the ``paths``, with the ``versions`` it is for, or None when none
        is given. ``app``: what one app sets, as `_setting` gives it.
    """
    code = text(seen.root)
    if LIBRARY not in code and not any(f".{name}(" in code for name in SETTINGS):
        return
    functions = {node.id: name for name, node in seen.functions}
    for function, node in seen.functions:
        around = node.parent
        if around is None or function == "<file>":
            continue
        if node.type == "method_definition":
            yield from _actions(node, node, function, functions)
        elif around.type == "public_field_definition":
            yield from _actions(around, node, function, functions)
    for function, listed in seen.calls.items():
        for _, call in listed:
            name = dotted(called(call)).rpartition(".")[2]
            if name in SETTINGS:
                yield Clue(function, None, {"is": "app", **_setting(name, given(call))}, [call.start_point.row + 1])


def decorators(node):
    """
    List what stands above a class or a method with an ``@``.

    Parameters
    ----------
    node : tree_sitter.Node
        The class or the method.

    Returns
    -------
    dict of str to tree_sitter.Node
        The call of each, by its name. One without brackets isn't there.
    """
    found = [part for part in node.named_children if part.type == "decorator"]
    if node.parent.type == "export_statement":
        found += [part for part in node.parent.named_children if part.type == "decorator"]
    before = node.prev_named_sibling if node.parent.type == "class_body" else None
    while before is not None and before.type in ("decorator", "comment"):
        found += [before] if before.type == "decorator" else []
        before = before.prev_named_sibling
    calls = [part.named_children[0] for part in found if part.named_children[0].type == "call_expression"]
    return {dotted(called(call)).rpartition(".")[2]: call for call in calls}


def _actions(member, node, function, functions):
    """
    Read what is above one method of a class.

    Parameters
    ----------
    member : tree_sitter.Node
        The method, or the field that holds a function.
    node : tree_sitter.Node
        The function.
    function : str
        Its full name.
    functions : dict of int to str
        Every function's full name in the file, by its node's id.

    Yields
    ------
    facts.seen.Clue
        One for each web method it answers.
    """
    above = decorators(member)
    verbs = [name for name in above if name in VERBS]
    if not verbs or member.parent.type != "class_body":
        return
    of_class = decorators(member.parent.parent)
    if "Controller" not in of_class:
        return
    starts, versions = _controller(given(of_class["Controller"]))
    if "Version" in above:
        versions = _versions(given(above["Version"])[0]) if given(above["Version"]) else None
    for name in sorted(verbs):
        ends = written(given(above[name])[0]) if given(above[name]) else [""]
        data = {
            "is": "action",
            "method": VERBS[name],
            "paths": [joined(start, end) for start in starts for end in ends],
            "versions": versions,
        }
        yield Clue(function, None, data, [above[name].start_point.row + 1], [{"here": functions[node.id]}])


def _controller(handed):
    """
    Read what ``@Controller`` is given.

    Parameters
    ----------
    handed : list of tree_sitter.Node
        Nothing, a path, or an object with more.

    Returns
    -------
    paths : list of str
        The paths that the ones of its methods come behind.
    versions : list of str or None
        The versions it is for.
    """
    if not handed:
        return [""], None
    if handed[0].type != "object":
        return written(handed[0]), None
    said = _pairs(handed[0])
    return written(said["path"]) if "path" in said else [""], _versions(said["version"]) if "version" in said else None


def _versions(node):
    """
    Read for which versions something is.

    Parameters
    ----------
    node : tree_sitter.Node
        The value.

    Returns
    -------
    list of str
        The versions. ``""`` for one that has no version in its path.
    """
    return ["" if "VERSION_NEUTRAL" in version else version for version in written(node)]


def _pairs(node):
    """
    Read an object.

    Parameters
    ----------
    node : tree_sitter.Node
        The object.

    Returns
    -------
    dict of str to tree_sitter.Node
        Its values by name.
    """
    return {field(part, "key"): part.child_by_field_name("value") for part in node.named_children if part.type == "pair"}


def _setting(name, handed):
    """
    Read a setting that changes every path.

    Parameters
    ----------
    name : str
        One of `SETTINGS`.
    handed : list of tree_sitter.Node
        What it is given.

    Returns
    -------
    dict
        ``prefix``, the start of every path, with ``exclude``, the paths that go without. Or ``version``, what is written before
        a version, with ``default``, the versions of whatever names none. Nothing when versions aren't in the path.
    """
    said = _pairs(handed[-1]) if handed and handed[-1].type == "object" else {}
    if name == "setGlobalPrefix":
        left_out = unwrapped(said.get("exclude"))
        parts = left_out.named_children if left_out is not None and left_out.type == "array" else []
        whole = [_pairs(part).get("path") if part.type == "object" else part for part in parts]
        exclude = [path for part in whole if part is not None and part.type != "spread_element" for path in written(part)]
        return {"prefix": written(handed[0])[0], "exclude": exclude} if handed else {}
    if "type" in said and not text(said["type"]).endswith(".URI"):
        return {}
    before = said.get("prefix")
    return {
        "version": "v" if before is None else "" if text(before) == "false" else written(before)[0],
        "default": _versions(said["defaultVersion"]) if "defaultVersion" in said else [""],
    }


class Apps:
    """
    The NestJS apps of a repo, with what each sets for its paths.

    Parameters
    ----------
    noted : list of rules.clues.Kept
        What `look_at_nest` noted as ``app``.
    """

    def __init__(self, noted):
        self.settings = {}
        for clue in noted:
            self.settings.setdefault(clue.file.rpartition("/")[0], {}).update(clue.data)

    def paths(self, clue):
        """
        List the full paths of a method.

        Parameters
        ----------
        clue : rules.clues.Kept
            An ``action``.

        Returns
        -------
        list of str
            The paths. The settings are those of the nearest folder above the file that starts an app.
        """
        folder = clue.file
        while folder and folder not in self.settings:
            folder = folder.rpartition("/")[0]
        app = self.settings.get(folder, {})
        versions = [""]
        if "version" in app:
            versions = app["default"] if clue.data["versions"] is None else clue.data["versions"]
        found = {}
        for path in clue.data["paths"]:
            bare = any(_covers(pattern, path) for pattern in app.get("exclude", ()))
            for version in versions:
                start = "" if bare else app.get("prefix", "")
                found[joined(start, app["version"] + version if version else "", path)] = True
        return list(found)


def _covers(pattern, path):
    """
    Tell whether a path is one of those that go without the prefix.

    Parameters
    ----------
    pattern : str
        A path as ``exclude`` has it, such as ``health{/*rest}``.
    path : str
        The path.

    Returns
    -------
    bool
        Whether it is.
    """
    stands_for = {"{": "(/.*)?", "/": "/.*", ":": "[^/]+"}
    parts = WILD.split(pattern.strip("/"))
    whole = "".join(stands_for[part[0]] if number % 2 else re.escape(part) for number, part in enumerate(parts))
    return re.fullmatch(whole, path.strip("/")) is not None
