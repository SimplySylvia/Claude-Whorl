"""Draw the first picture of the map: the apps of a repo, and what they use."""

from ..flows.lists import draw_lists
from ..layout.folders import counted
from ..layout.sheets import MOST_BOXES
from ..layout.words import Ids
from ..store.ids import place_id
from .apps import find_apps, seen_in
from .known import Service
from .uses import find_uses, owner_of, ways_to

LANGUAGES = {"PostgreSQL": "pg", "Redis": "redis"}
"""The viewer's short name for a store that has one."""

LOGOS = {
    "React": "react", "NestJS": "nestjs", "Express": "express", "Fastify": "fastify", "Redis": "redis",
    "PostgreSQL": "postgresql", "Stripe": "stripe", "Datadog": "datadog", "GitHub": "github", "Node.js": "nodedotjs",
    "Next.js": "nextdotjs", "Angular": "angular", "Vue": "vuedotjs", "Hono": "hono",
    "Cloudflare Workers": "cloudflareworkers", "React Router": "reactrouter", "Astro": "astro", "Expo": "expo",
    "Tauri": "tauri", "Svelte": "svelte", "Nuxt": "nuxt", "Remix": "remix", "Koa": "koa", "Electron": "electron",
    "MongoDB": "mongodb", "ClickHouse": "clickhouse", "MySQL": "mysql", "SQLite": "sqlite", "Supabase": "supabase",
    "Firebase": "firebase", "Elasticsearch": "elasticsearch", "Meilisearch": "meilisearch", "Kafka": "apachekafka",
    "RabbitMQ": "rabbitmq", "Sentry": "sentry", "PostHog": "posthog", "Mixpanel": "mixpanel", "Resend": "resend",
    "Clerk": "clerk", "Auth0": "auth0", "Anthropic": "anthropic", "Google AI": "googlegemini", "Sanity": "sanity",
    "Linear": "linear",
}  # fmt: skip
"""The viewer's logo for what has one."""

ORDER = ("service", "queue", "db", "external")
"""Which boxes come first."""

TOGETHER = {
    "file storage": "File storage", "payments": "Payments", "email": "Email", "messages to people": "Messages to people",
    "AI models": "AI models", "sign-in": "Sign-in", "errors and usage": "Errors and usage", "outside service": "Other services",
}  # fmt: skip
"""What a box says that stands for all outside services of one sort."""

MOST_OUTSIDE = 6
"""How many outside services have a box each. With more, those of one sort share a box."""

MOST_IN_COLUMN = 6
"""How many boxes stand below each other."""

IN_ROW = 4
"""How many boxes that no wire touches stand beside each other."""


def draw_system(db, root, title, flows):
    """
    Draw the apps and what they use.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    root : pathlib.Path
        The top of the repo.
    title : str
        The repo's own name.
    flows : list of tuple of (entries.find.Entry, dict)
        Every place where work enters, and its picture.

    Returns
    -------
    system : dict or None
        The picture. None when nothing in the repo is an app, as in a library.
    lists : list of dict
        The lists of each app's routes, workers and timed jobs.
    others : list of tuple of (entries.find.Entry, dict)
        The flows that no app reaches.
    """
    texts = _texts(db, root)
    code = [path for (path,) in db.execute("SELECT path FROM files WHERE kind != 'settings' ORDER BY path")]
    apps = [app for app in find_apps(texts, title) if any(path.startswith(app.folder) for path in code)]
    if not apps:
        return None, [], flows
    folders = _folders(texts, apps)
    uses = find_uses(db, folders, texts)
    mine, others = _shared_out(flows, folders, uses)
    boxes, lists, wires, stands_for = {}, [], set(), _together(uses)
    for app in apps:
        about = (f"app-{place_id(app.folder)}", app.name if len(apps) > 1 else "")
        ways_in, pictures = draw_lists(mine[app.folder], about)
        lists += pictures
        boxes[app.folder] = _app_box(app, title, ways_in, _calls_in(db, app, folders))
        answers = any(entry.kind == "queue" for entry, _ in mine[app.folder])
        for service, names in uses[app.folder].services.items():
            shown = stands_for[service]
            built_with = {service.name} if shown is not service else uses[app.folder].packages[service]
            boxes.setdefault(shown, _service_box(shown))["tech"]["stack"] += built_with
            for way in ways_to(service, names, answers):
                wires.add((shown, app.folder, way) if way == "subscribes" else (app.folder, shown, way))
    graph = {"id": "system", "title": title, "layer": "L0", "kind": "system"}
    return _drawn(graph, boxes, wires), lists, others


def put_folders_in(system, places, files):
    """
    Let each app lead to its own code, and add a box that leads to all of it.

    Parameters
    ----------
    system : dict
        The picture of the apps, which is changed.
    places : list of dict
        The pictures of folders and files, with the front page first.
    files : int
        How many files the map has.
    """
    front, *others = [picture["graph"] for picture in places]
    apps = [box for box in system["nodes"] if box["kind"] == "service"]
    for box in apps:
        if (folder := box["repo"]["path"]) == ".":
            code = front["id"]
        else:  # a folder with one thing in it has no picture: the way leads on to what is in it
            inside = [graph for graph in others if graph.get("file", "").startswith(folder) and "~" not in graph["id"]]
            code = min(inside, key=lambda graph: (len(graph["file"]), graph["file"]))["id"] if inside else None
        if code:
            box["opens"] = [*box.get("opens", ()), code]
    if len(apps) > 1 or apps[0]["repo"]["path"] != ".":
        joined = {wire[end] for wire in system["edges"] for end in ("from", "to")}
        alone = sum(box["id"] not in joined for box in system["nodes"])
        below = 1 + max((box["pos"]["y"] for box in system["nodes"] if box["id"] in joined), default=-1)
        box = {"id": "system#All_folders_and_files", "kind": "folder", "label": "All folders and files", "sub": counted(files, "file")}
        system["nodes"].append({**box, "opens": [front["id"]], "pos": {"x": alone % IN_ROW, "y": below + alone // IN_ROW}})


def _together(uses):
    """
    Let outside services of one sort share a box when there are many.

    Parameters
    ----------
    uses : dict of str to uses.Uses
        What each app reaches.

    Returns
    -------
    dict of known.Service to known.Service
        What to draw for each service: itself, or all of its sort.
    """
    services = sorted({service for about in uses.values() for service in about.services})
    sorts = {}
    for service in services:
        if service.kind == "external":
            sorts.setdefault(service.about, []).append(service)
    found = {service: service for service in services}
    if sum(map(len, sorts.values())) > MOST_OUTSIDE:
        for about, group in sorts.items():
            if len(group) > 1:
                all_of_it = Service(TOGETHER[about], "external", ", ".join(service.name for service in group), group[0].icon)
                found.update(dict.fromkeys(group, all_of_it))
    return found


def _texts(db, root):
    """
    Read the settings files.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    dict of str to str
        What each holds, by path.
    """
    texts = {}
    for (path,) in db.execute("SELECT path FROM files WHERE kind = 'settings' ORDER BY path"):
        try:
            texts[path] = (root / path).read_text(encoding="utf-8", errors="replace")
        except OSError:  # gone since the map was made
            continue
    return texts


def _folders(texts, apps):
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
        manifests = [path for path in texts if path.rpartition("/")[2] in ("package.json", "project.json")]
        found = dict.fromkeys((path.rpartition("/")[0] + "/" if "/" in path else "" for path in manifests), False) | found
    return found


def _shared_out(flows, folders, uses):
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


def _calls_in(db, app, folders):
    """
    List the packages that an app's own code calls, when its files don't say what it is built on.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    app : apps.App
        The app.
    folders : dict of str to bool
        The folder of every package, and whether it is an app.

    Returns
    -------
    set of str
        The packages. Empty when the app's files do say.
    """
    if app.framework:
        return set()
    rows = db.execute("SELECT DISTINCT n.file, c.to_name FROM calls c JOIN nodes n ON n.id = c.caller WHERE c.leads = 'package'")
    return {to for file, to in rows if file.startswith(app.folder) and owner_of(file, folders) == app.folder}


def _app_box(app, title, ways_in, calls):
    """
    Make the box of an app.

    Parameters
    ----------
    app : apps.App
        The app.
    title : str
        The repo's own name.
    ways_in : list of layout.sheets.Thing
        The boxes that lead to its routes, workers and timed jobs.
    calls : set of str
        The packages its code calls, from `_calls_in`.

    Returns
    -------
    dict
        The box, without an id and a place.
    """
    framework, icon = (app.framework, app.icon) if app.framework else seen_in(calls) or ("Node.js", app.icon)
    box = {"kind": "service", "label": app.name, "sub": " · ".join([framework, *(way.box["sub"] for way in ways_in)])}
    if ways_in:
        box["opens"] = [way.box["opens"][0] for way in ways_in]
    box["repo"] = {"name": title, "path": app.folder or ".", "manifest": app.manifest}
    box["tech"] = {"language": "ts" if icon == "browser" else "node", "stack": [*app.stack], "runs_on": app.runs_on}
    return {**box, "icon": icon, **({"logo": LOGOS[framework]} if framework in LOGOS else {})}


def _service_box(service):
    """
    Make the box of a database, a queue or an outside service.

    Parameters
    ----------
    service : known.Service
        The service.

    Returns
    -------
    dict
        The box, without an id and a place.
    """
    language = LANGUAGES.get(service.name, "ext" if service.kind == "external" else service.kind)
    tech = {"language": language, "stack": [], "runs_on": "outside this repo" if service.kind == "external" else "not said in the repo"}
    logo = {"logo": LOGOS[service.name]} if service.name in LOGOS else {}
    return {"kind": service.kind, "label": service.name, "sub": service.about, "tech": tech, "icon": service.icon, **logo}


def _drawn(graph, boxes, wires):
    """
    Give the boxes their ids and places, and draw the wires.

    Parameters
    ----------
    graph : dict
        The picture's record.
    boxes : dict of (str or known.Service) to dict
        The boxes: an app by its folder, anything else by its service.
    wires : set of tuple
        From, to, and the kind.

    Returns
    -------
    dict
        ``graph``, ``nodes`` and ``edges``, as graph.json holds them.
    """
    used = {key: sum(key in wire[:2] for wire in wires) for key in boxes}
    ranked = sorted(boxes, key=lambda key: (ORDER.index(boxes[key]["kind"]), -used[key], boxes[key]["label"], str(key)))
    shown = ranked[:MOST_BOXES]
    if left_out := len(ranked) - len(shown):
        graph = {**graph, "note": f"{counted(left_out, 'outside service')} not drawn"}
    ids = Ids(graph["id"])
    names = {key: ids.new(boxes[key]["label"]) for key in shown}
    wires = sorted((wire for wire in wires if names.keys() >= set(wire[:2])), key=lambda wire: (shown.index(wire[0]), shown.index(wire[1]), wire[2]))
    places = _placed(shown, boxes, {key for wire in wires for key in wire[:2]})
    nodes = []
    for key in shown:
        box, (column, row) = boxes[key], places[key]
        box["tech"]["stack"] = sorted(set(box["tech"]["stack"])) if box["kind"] != "service" else box["tech"]["stack"]
        nodes.append({"id": names[key], **box, "pos": {"x": column, "y": row}})
    edges = [{"from": names[start], "to": names[end], "kind": kind, "source": "static"} for start, end, kind in wires]
    return {"graph": graph, "nodes": nodes, "edges": edges}


def _placed(keys, boxes, joined):
    """
    Give the boxes their places: apps on the left, what keeps data and work beside them, and outside services on the right.

    Parameters
    ----------
    keys : list
        The boxes to place, in order.
    boxes : dict of (str or known.Service) to dict
        The boxes.
    joined : set
        The boxes that a wire touches.

    Returns
    -------
    dict of (str or known.Service) to tuple of (int, int)
        The column and the row of each. Shorter columns stand in the middle of the tallest one. Boxes that no wire touches
        stand together, below the others.
    """
    groups = [[key for key in keys if key in joined and boxes[key]["kind"] in kinds] for kinds in (("service",), ("queue", "db"), ("external",))]
    columns = []
    for group in groups:
        parts = -(-len(group) // MOST_IN_COLUMN)
        columns += [group[part::parts] for part in range(parts)]
    tallest = max(map(len, columns), default=0)
    alone = {key: (at % IN_ROW, tallest + at // IN_ROW) for at, key in enumerate(key for key in keys if key not in joined)}
    return alone | {key: (at, (tallest - len(column)) // 2 + row) for at, column in enumerate(columns) for row, key in enumerate(column)}
