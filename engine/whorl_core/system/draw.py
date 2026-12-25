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

MOST_QUEUES = 6
"""How many queues have a box each. With more, one box stands for all queues of a library."""


def draw_system(db, root, title, flows, work):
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
    work : dict
        What each call hands out, as `entries.handed.handed_out` gives it.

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
    queues = _queues(work, mine, uses)
    boxes, lists, wires, stands_for = {}, [], _between(work, mine, uses), _together(uses)
    for app in apps:
        about = (f"app-{place_id(app.folder)}", app.name if len(apps) > 1 else "")
        ways_in, pictures = draw_lists(mine[app.folder], about)
        lists += pictures
        boxes[app.folder] = _app_box(app, title, ways_in, _calls_in(db, app, folders))
        answers = any(entry.kind == "queue" for entry, _ in mine[app.folder])
        for service, names in uses[app.folder].services.items():
            if service.kind == "queue" and queues[app.folder]:
                for queue, ways in queues[app.folder].items():
                    box = boxes.setdefault(queue, _queue_box(queue, flows))
                    box["tech"]["stack"] += uses[app.folder].packages[service]
                    wires.update((queue, app.folder, way) if way == "subscribes" else (app.folder, queue, way) for way in ways)
                continue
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
        box = {"id": "system#All_folders_and_files", "kind": "folder", "label": "All folders and files", "sub": counted(files, "file")}
        system["nodes"].append({**box, "opens": [front["id"]]})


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


def _queues(work, mine, uses):
    """
    Name the queues and events of each app.

    Parameters
    ----------
    work : dict of tuple of (str, int, str) to list of entries.handed.Handed
        What each call hands out.
    mine : dict of str to list of tuple of (entries.find.Entry, dict)
        The flows of each app, by its folder.
    uses : dict of str to uses.Uses
        What each app reaches.

    Returns
    -------
    dict of str to dict of known.Service to set of str
        For each app, its queues with the kinds of wires to them. None are named for an app with two libraries for queues, since
        the code doesn't say which of them a queue belongs to, and none for any app when there are more than `MOST_QUEUES`.
    """
    found = {}
    for app, about in uses.items():
        libraries = [service for service in about.services if service.kind == "queue"]
        ways = [(one.to, "emits") for handed in work.values() for one in handed if one.way == "emits" and one.node in about.nodes]
        ways += [(entry.path, "subscribes") for entry, _ in mine[app] if entry.kind == "queue" and entry.named]
        found[app] = {}
        for name, way in ways if len(libraries) == 1 else ():
            queue = Service(name, "queue", f"{libraries[0].name} queue", libraries[0].icon)
            found[app].setdefault(queue, set()).add(way)
    many = len({queue for about in found.values() for queue in about}) > MOST_QUEUES
    return {app: {} if many else about for app, about in found.items()}


def _between(work, mine, uses):
    """
    Find which apps ask another one for something.

    Parameters
    ----------
    work : dict
        What each call hands out.
    mine : dict of str to list of tuple of (entries.find.Entry, dict)
        The flows of each app, by its folder.
    uses : dict of str to uses.Uses
        What each app reaches.

    Returns
    -------
    set of tuple of (str, str, str)
        The app that asks, the one with the route, and the kind of wire.
    """
    routes = {}
    for app, flows in mine.items():
        for entry, _ in flows:
            routes.setdefault(entry, set()).add(app)
    found = set()
    for one in [one for handed in work.values() for one in handed if one.way == "http_call"]:
        answers = set().union(*(routes.get(entry, ()) for entry in one.picked_up))
        found |= {(app, other, one.way) for app, about in uses.items() if one.node in about.nodes and app not in answers for other in answers}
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


def _queue_box(queue, flows):
    """
    Make the box of one queue or event.

    Parameters
    ----------
    queue : known.Service
        The queue.
    flows : list of tuple of (entries.find.Entry, dict)
        Every place where work enters, and its picture.

    Returns
    -------
    dict
        The box, which opens the flows of what picks up its work.
    """
    opens = [picture["graph"]["id"] for entry, picture in flows if (entry.kind, entry.path) == ("queue", queue.name)]
    return {**_service_box(queue), "topic": queue.name, **({"opens": opens} if opens else {})}


def _drawn(graph, boxes, wires):
    """
    Give the boxes their ids, and draw the wires.

    Parameters
    ----------
    graph : dict
        The picture's record.
    boxes : dict of (str or known.Service) to dict
        The boxes: an app by its folder, anything else by its service. That of a named queue has its ``topic``.
    wires : set of tuple
        From, to, and the kind.

    Returns
    -------
    dict
        ``graph``, ``nodes`` and ``edges``, as graph.json holds them. The boxes have no place yet.
    """
    used = {key: sum(key in wire[:2] for wire in wires) for key in boxes}
    ranked = sorted(boxes, key=lambda key: (ORDER.index(boxes[key]["kind"]), -used[key], boxes[key]["label"], str(key)))
    shown = ranked[:MOST_BOXES]
    if left_out := len(ranked) - len(shown):
        graph = {**graph, "note": f"{counted(left_out, 'outside service')} not drawn"}
    ids = Ids(graph["id"])
    names = {key: ids.new(boxes[key]["label"]) for key in shown}
    wires = sorted((wire for wire in wires if names.keys() >= set(wire[:2])), key=lambda wire: (shown.index(wire[0]), shown.index(wire[1]), wire[2]))
    nodes, topics = [], {key: box.pop("topic") for key, box in boxes.items() if "topic" in box}
    for key in shown:
        box = boxes[key]
        box["tech"]["stack"] = sorted(set(box["tech"]["stack"])) if box["kind"] != "service" else box["tech"]["stack"]
        nodes.append({"id": names[key], **box})
    edges = [{"from": names[start], "to": names[end], "kind": kind, "source": "static"} for start, end, kind in wires]
    for (start, end, _), edge in zip(wires, edges, strict=True):
        if topic := topics.get(start) or topics.get(end):
            edge["topic"] = topic
    return {"graph": graph, "nodes": nodes, "edges": edges}
