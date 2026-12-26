"""Follow the calls of each app to the databases, queues and outside services they end at."""

import re
from typing import NamedTuple

from ..entries.find import TESTS
from ..facts.python.syntax import DATABASE
from .known import ENGINES, ORMS, database, service_of
from .python import driven_by, python_parts

WRITES = re.compile(
    r"(create(?!_\w*engine)|update|upsert|delete|insert|save|set|add|push|remove|destroy|replace|increment|decrement|expire"
    r"|hset|del|incr|decr|lpush|rpush|[sz]add|\$execute|bulk|commit|index|put)", re.IGNORECASE
)  # fmt: skip
"""How the name of a call begins that changes what is kept."""

READS = re.compile(
    r"(find|get|select|query|count|aggregate|groupBy|read|list|search|hget|mget|lrange|exists|scan|\$query|from|join|filter|values|scalar)",
    re.IGNORECASE,
)
"""How the name of a call begins that only looks."""

HANDS_OUT = re.compile(r"(add|send|publish|trigger|enqueue|dispatch|emit|schedule|create|batch|notify)", re.IGNORECASE)
"""How the name of a call begins that puts work in a queue."""

PROVIDER = re.compile(r"\bdatasource\s+\w+\s*\{[^}]*?\bprovider\s*=\s*\"(\w+)\"")
"""The line of a Prisma schema that names the database."""


FOLLOWED = """
    SELECT DISTINCT caller, CASE leads WHEN 'value' THEN name ELSE '' END, to_node, to_file FROM calls WHERE leads IN ('function', 'value')
"""
"""The calls to follow. What they say only matters for a value, such as ``prisma.user.create``."""


class Uses(NamedTuple):
    """
    What an app reaches.

    Attributes
    ----------
    nodes : set of str
        The ids of the functions it can run, its own and those of the packages it shares with others.
    services : dict of known.Service to set of str
        The services it uses, each with the last part of the names of the calls that lead there.
    packages : dict of known.Service to set of str
        The packages those calls lead to.
    """

    nodes: set
    services: dict
    packages: dict


def owner_of(file, apps):
    """
    Name the app a file is part of.

    Parameters
    ----------
    file : str
        The file.
    apps : dict of str to bool
        The folder of every package, and whether it is an app.

    Returns
    -------
    str or None
        The app's folder. None for a file of a package that apps share.
    """
    folder = file
    while folder:
        folder = folder.rstrip("/").rpartition("/")[0]
        folder = folder and folder + "/"
        if folder in apps:
            return folder if apps[folder] else None
    return None


def find_uses(db, folders, texts):
    """
    Find what each app reaches.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    folders : dict of str to bool
        The folder of every package, and whether it is an app.
    texts : dict of str to str
        What the settings files hold, by path.

    Returns
    -------
    dict of str to Uses
        By the app's folder.
    """
    paths = {path for (path,) in db.execute("SELECT path FROM files WHERE kind != 'settings'") if not TESTS.search(path)}
    files = {node: file for node, file in db.execute("SELECT id, file FROM nodes") if file in paths}
    outside = {file: node for file, node in db.execute("SELECT file, id FROM nodes WHERE name = '<file>'") if file in paths}
    leads = {}
    for caller, name, node, file in db.execute(FOLLOWED):
        if caller in files and (target := node or outside.get(file)) in files:
            leads.setdefault(caller, {}).setdefault(target, []).append(name)
    known, packages = {}, {}
    for (to,) in db.execute("SELECT DISTINCT to_name FROM calls WHERE leads = 'package'").fetchall():
        if ORMS.fullmatch(to) or service_of(to):
            known[to] = service_of(to)
    for caller, name, to in db.execute("SELECT DISTINCT caller, name, to_name FROM calls WHERE leads = 'package'"):
        if to in known:
            packages.setdefault(caller, []).append((name, to))
    # A session of SQLAlchemy is mostly handed to a function, so nothing leads from it to the package, which stays unsaid.
    for caller, name in db.execute("SELECT DISTINCT caller, name FROM calls WHERE leads IN ('unresolved', 'value') AND await"):
        if files.get(caller, "").endswith(".py") and DATABASE.search(name):
            packages.setdefault(caller, []).append((name, ""))
            known[""] = None
    owners = {file: owner_of(file, folders) for file in outside}
    engines = _engines(texts)
    found = {}
    for app in sorted(folder for folder, is_app in folders.items() if is_app):
        nodes = _reached([node for node, file in files.items() if owners.get(file) == app], leads)
        found[app] = _services(app, nodes, leads, packages, known, engines)
    return found


def _reached(start, leads):
    """
    Follow calls as far as they go.

    Parameters
    ----------
    start : list of str
        The functions to start from.
    leads : dict of str to dict
        What each function calls.

    Returns
    -------
    set of str
        Those functions, and every one that they lead to.
    """
    reached, waiting = set(start), [*start]
    while waiting:
        for node in leads.get(waiting.pop(), ()):
            if node not in reached:
                reached.add(node)
                waiting.append(node)
    return reached


def _services(app, nodes, leads, packages, known, engines):
    """
    List the services that some functions use.

    Parameters
    ----------
    app : str
        The app's folder.
    nodes : set of str
        The functions.
    leads : dict of str to dict
        What each function calls, with the names used for a value of another file.
    packages : dict of str to list of tuple of (str, str)
        What each function calls in packages: the name in the code, and the package.
    known : dict of str to known.Service or None
        The service of each of those packages. None for one that reaches a database without saying which.
    engines : dict of str to str
        The database of each Prisma schema, by its folder.

    Returns
    -------
    Uses
        What they reach. A client that another file makes counts with the calls on it: ``prisma.user.create`` changes data.
    """
    calls, unnamed, orms = {}, set(), set()
    for node in nodes:
        names = [*packages.get(node, ())]
        for target, on_value in leads.get(node, {}).items():
            made = {to for _, to in packages.get(target, ())}
            if len({known[to] for to in made}) == 1:  # with two clients in a file, a name doesn't say which one it is called on
                names += [(name, to) for to in sorted(made) for name in on_value if name]
        for name, to in names:
            last = name.rpartition(".")[2]
            if known[to] is None:
                unnamed.add(last)
                orms.add(to)
            else:
                said, through = calls.setdefault(known[to], (set(), set()))
                said.add(last)
                through.add(to)
    if unnamed:
        kept = [service for service in calls if service.kind == "db" and service.about == "database"]
        near = max((folder for folder in engines if app.startswith(folder)), key=len, default=None)
        named = engines[near] if near is not None else next(iter(engines.values()), "")
        for service in [database(named)] if named or not kept else kept[:1]:
            said, through = calls.setdefault(service, (set(), set()))
            said.update(unnamed)
            through.update(orms)
    ways, through = ({service: about[at] for service, about in calls.items()} for at in (0, 1))
    return Uses(nodes, ways, {service: _outermost(names) for service, names in through.items()})


def _outermost(packages):
    """
    Leave out the parts of a Python package that is named itself.

    Parameters
    ----------
    packages : set of str
        The names, such as ``django.db`` and ``django.db.models``.

    Returns
    -------
    set of str
        Only the outer ones: ``django.db``.
    """
    return {name for name in packages if name and not any(name.startswith(f"{other}.") for other in packages if other)}


def _engines(texts):
    """
    Read which databases Prisma is set up for, and which one the packages of a Python app speak to.

    Parameters
    ----------
    texts : dict of str to str
        What the settings files hold, by path.

    Returns
    -------
    dict of str to str
        The name of each database, by the folder of its schema or of the app.
    """
    parts = python_parts(texts).values()
    found = {f"{part.folder}/" if part.folder else "": name for part in parts if (name := driven_by(part.needs))}
    for path in sorted(texts):
        if path.endswith(".prisma") and (said := PROVIDER.search(texts[path])) and said[1] in ENGINES:
            found[path.rpartition("/")[0].removesuffix("prisma")] = ENGINES[said[1]]
    return found


def ways_to(service, names, answers):
    """
    Say how an app uses a service.

    Parameters
    ----------
    service : known.Service
        The service.
    names : set of str
        The last part of the names of the calls that lead there.
    answers : bool
        Whether the app has code that a queue starts.

    Returns
    -------
    list of str
        The kinds of wires, as graph.json has them. ``subscribes`` runs from the queue to the app.
    """
    if service.kind == "queue":
        ways = ["emits"] if not answers or any(HANDS_OUT.match(name) for name in names) else []
        return [*ways, *(["subscribes"] if answers else [])]
    if service.kind == "db":
        return ["reads" if not any(WRITES.match(name) for name in names) and any(READS.match(name) for name in names) else "writes"]
    return ["http_call"]


def folders_of(texts, apps):
    """
    List the packages of a repo.

    Parameters
    ----------
    texts : dict of str to str
        What the settings files hold, by path.
    apps : list of apps.App
        The apps.

    Returns
    -------
    dict of str to bool
        The folder of each, and whether it is an app. When the repo itself is the only app, all of the code is its own.
    """
    found = {app.folder: True for app in apps}
    if list(found) != [""]:
        manifests = [path for path in texts if path.rpartition("/")[2] in ("package.json", "project.json", "pyproject.toml")]
        found = dict.fromkeys((path.rpartition("/")[0] + "/" if "/" in path else "" for path in manifests), False) | found
    return found


def shared_out(flows, folders, uses):
    """
    Give each app its flows.

    Parameters
    ----------
    flows : list of tuple of (entries.find.Entry, dict)
        Every place where work enters, and its picture.
    folders : dict of str to bool
        The folder of every package, and whether it is an app.
    uses : dict of str to uses.Uses
        What each app reaches.

    Returns
    -------
    mine : dict of str to list
        The flows of each app, by its folder. One in a package that several apps share is in the list of each that reaches it.
    others : list
        The rest.
    """
    mine, others = {folder: [] for folder in uses}, []
    for flow in flows:
        entry = flow[0]
        owner = owner_of(entry.file, folders)
        reached = [owner] if owner is not None else [app for app, about in uses.items() if {entry.node, *entry.runs} & about.nodes]
        for app in reached:
            mine[app].append(flow)
        if not reached:
            others.append(flow)
    return mine, others


def settings_texts(db):
    """
    Get the settings files.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    dict of str to str
        What each holds, by path.
    """
    return dict(db.execute("SELECT path, text FROM settings ORDER BY path"))
