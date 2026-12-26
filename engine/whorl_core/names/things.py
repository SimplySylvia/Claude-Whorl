"""List what can have a friendly name, with the facts that a name is made from."""

import re
from collections import Counter
from typing import NamedTuple

from ..entries.find import entries
from ..entries.handed import handed_out
from ..export.graph import app_name
from ..flows.make import draw_flows
from ..layout.contents import owners
from ..layout.words import function_label
from ..system.draw import apps_in, draw_system
from .keys import key_of_app, key_of_code, key_of_flow, uses

TESTS = re.compile(r"(^|[/._-])(tests?|specs?|mocks?|stories|fixtures?|e2e|cypress|playwright)([/._-])")
"""Files that only run while the app is tested, with what helps those."""

MOST_PATHS = 12
"""How many beginnings of paths are told of an app."""

MOST_LINES = 14
"""How many lines of a function are told."""

MOST_WIDE = 160
"""How much of a line is told, in characters."""


class Thing(NamedTuple):
    """
    Something that can have a name.

    Attributes
    ----------
    box : str
        The box the name goes to.
    about : str
        What is known of it, for Claude to read.
    key : str
        What tells whether it is still the same, from `keys`.
    file : str or None
        The file that its code is in, for a flow or a function.
    """

    box: str
    about: str
    key: str
    file: str | None = None


def ways_in(db, root):
    """
    List the apps and the flows.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    apps : list of Thing
        In the order of the first picture.
    flows : list of Thing
        In the order of the code.
    """
    found = entries(db)
    work = handed_out(db, found)
    every = {id for [id] in db.execute("SELECT id FROM nodes")}
    drawn = draw_flows(db, found, work, owners(db), every)
    system, _, _ = draw_system(db, app_name(root), drawn, work, apps_in(db, app_name(root)))
    apps = [box for box in system["nodes"] if box["kind"] == "service"] if system else []
    return [_app(box, system, drawn) for box in apps], [_flow(entry, picture) for entry, picture in drawn]


def functions(db, root):
    """
    List the functions that others lean on most.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    root : pathlib.Path
        The top of the repo.

    Yields
    ------
    Thing
        The function that is called from the most places first. Those of tests, and those with no name, are left out,
        and so are calls by
        tests.
    """
    rows = db.execute("SELECT id, file, name, first_line, last_line FROM nodes").fetchall()
    tests = {id for id, file, *_ in rows if TESTS.search(file)}
    called = Counter(to for by, to in db.execute("SELECT caller, to_node FROM calls WHERE leads = 'function'") if by not in tests)
    shown_in, lines_of = owners(db), {}
    for id, file, name, first, last in sorted(rows, key=lambda row: (-called[row[0]], row[1], row[3], row[2])):
        if shown_in[id] != id or id in tests or "<" in name.rpartition("/")[2]:
            continue
        if file not in lines_of:
            lines_of[file] = (root / file).read_bytes().decode("utf-8", "replace").splitlines()
        code = lines_of[file][first - 1 : last]
        shown = [line[:MOST_WIDE] for line in code[:MOST_LINES]]
        more = [f"… {len(code) - MOST_LINES} more lines"] if len(code) > MOST_LINES else []
        about = f"{function_label(file, name)} in {file}:{first}, called from {called[id]} places"
        yield Thing(f"fn-{id}#fn", "\n    ".join([about, *shown, *more]), key_of_code(code), file)


def _app(box, system, drawn):
    """
    Describe an app.

    Parameters
    ----------
    box : dict
        Its box.
    system : dict
        The first picture.
    drawn : list of tuple of (entries.find.Entry, dict)
        Every flow and its picture.

    Returns
    -------
    Thing
        With its framework, what it uses, and what its paths begin with when they are its own.
    """
    path = box.get("repo", {}).get("path", ".")
    mine = [entry.path for entry, _ in drawn if entry.kind == "route" and (path == "." or entry.file.startswith(f"{path}/"))]
    begins = Counter(re.sub(r"^/(?:api/|v\d+/)*", "/", one).split("/")[1] for one in mine if "/" in one)
    top = [f"/{word}" for word, _ in sorted(begins.items(), key=lambda item: (-item[1], item[0])) if word][:MOST_PATHS]
    used = uses(box, system["nodes"], system["edges"])
    facts = [
        box["label"],
        f"in {path}",
        box.get("sub"),
        used and f"uses {', '.join(used)}",
        top and f"paths begin with {' '.join(top)}",
    ]
    return Thing(box["id"], " · ".join(fact for fact in facts if fact), key_of_app(box, system["nodes"], system["edges"]))


def _flow(entry, picture):
    """
    Describe a flow.

    Parameters
    ----------
    entry : entries.find.Entry
        Where work enters.
    picture : dict
        Its picture.

    Returns
    -------
    Thing
        With its place and its steps.
    """
    first, *steps = picture["nodes"]
    said = [f"{box['label']} ({condition})" if (condition := _condition(box)) else box["label"] for box in steps]
    about = f"{picture['graph']['title']} · {picture['graph']['seed']} · {'; '.join(said) or 'no steps are known'}"
    return Thing(first["id"], about, key_of_flow(picture["nodes"]), entry.file)


def _condition(box):
    """
    Get when a step is taken.

    Parameters
    ----------
    box : dict
        The step.

    Returns
    -------
    str or None
        Such as ``if !order``. None when it is always taken, or that isn't known.
    """
    sub = box.get("sub", "")
    return sub.partition(" · ")[0] if sub.startswith("if ") else None
