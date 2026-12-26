"""Draw what the app is deployed on: a picture for each platform, one layer above the apps."""

from ..layout.folders import counted
from ..layout.words import Ids
from ..store.ids import place_id
from .arrange import arrange, frames, put_started_last, zone_of
from .facts import say
from .match import can_run_app
from .sorts import RUNS, STORES, WORK
from .values import Unknown

MOST = 30
"""How many boxes a picture has before parts of one sort share a box."""

ICONS = {
    "service": "server", "function": "bolt", "job": "cog", "site": "browser", "machine": "server", "bucket": "bucket",
    "queue": "queue", "topic": "bell", "workflow": "flow", "schedule": "clock", "way in": "gate", "way out": "ext", "secret": "key",
    "sign-in": "key", "email": "mail", "analytics": "gauge", "module": "folder", "cluster": "box",
}  # fmt: skip
"""The viewer's pictogram for each sort. The others are drawn as a store."""

SHARE = 0.4
"""How many of the names have to begin the same for the boxes to leave that out."""

ORDER = ("way in", "site", *RUNS, *WORK, *STORES)
"""Which boxes come first. The rest follow."""

LISTED = "platforms"
"""The picture that leads to the others when there are several."""


def draw_platforms(placed, apps):
    """
    Draw every platform.

    Parameters
    ----------
    placed : list of match.Placed
        The platforms, and which app each part runs.
    apps : dict of str to dict
        The box of each app on the System picture, by its folder.

    Returns
    -------
    list of dict
        The pictures. With several platforms the first has a box for each of them.
    """
    drawn = [_draw(platform, matches, apps) for platform, matches in placed]
    if len(drawn) < 2:
        return drawn
    ids, boxes = Ids(LISTED), []
    for at, ((platform, _), picture) in enumerate(zip(placed, drawn, strict=True)):
        boxes.append(
            {
                "id": ids.new(picture["graph"]["title"]),
                "kind": "resource",
                "label": platform.folder or platform.by,
                "sub": f"{platform.by} · {counted(len(platform.parts), 'part')}",
                "icon": "box",
                "opens": [picture["graph"]["id"]],
                "pos": {"x": at % 3, "y": at // 3},
            }
        )
    graph = {"id": LISTED, "title": "Where it runs", "layer": "platform", "kind": "platform"}
    return [{"graph": graph, "nodes": boxes, "edges": []}, *drawn]


def _draw(platform, matches, apps):
    """
    Draw one platform.

    Parameters
    ----------
    platform : find.Platform
        The platform.
    matches : dict of str to match.Match
        The app that a part runs, by the part's address.
    apps : dict of str to dict
        The box of each app on the System picture, by its folder.

    Returns
    -------
    dict
        ``graph``, ``nodes`` and ``edges``, as graph.json holds them.
    """
    groups, start = _groups(platform.parts, matches), _common_start([part.name for part in platform.parts])
    group_of = {part.address: key for key, parts in groups.items() for part in parts}
    runs = {key: "service" if parts[0].address in matches else parts[0].sort for key, parts in groups.items()}
    zones = {key: zone_of(runs[key], parts[0].network) for key, parts in groups.items()}
    wires = {}
    for wire in platform.wires:
        ends = group_of[wire.start], group_of[wire.end]
        if ends[0] != ends[1] and ends[1] != "secret":  # nearly everything reads one, so the box says who instead
            wires.setdefault(ends, wire.how)
            if wire.how != "may use":
                wires[ends] = wire.how
    put_started_last(zones, runs, wires)
    places = arrange(zones, sorted(wires))
    title = f"{platform.by} · {platform.folder}" if platform.folder else platform.by
    graph = {
        "id": f"platform-{place_id(f'{platform.by} {platform.folder}')}",
        "title": title,
        "layer": "platform",
        "kind": "platform",
    }
    if platform.also:
        graph["note"] = f"Deployed the same way: {', '.join(folder or 'top of the repo' for folder in platform.also)}"
    ids, nodes, names = Ids(graph["id"]), [], {}
    readers = [
        part.name for part in platform.parts if any(w.start == part.address and group_of[w.end] == "secret" for w in platform.wires)
    ]
    for key, parts in groups.items():
        match = matches.get(parts[0].address)
        box = _box(parts[0], match, apps.get(match.app) if match else None) if len(parts) == 1 else _shared(parts)
        if key == "secret":
            box = _shared(parts, "Secrets")
            box["resource"]["read_by"] = readers
        names[key] = ids.new(parts[0].name if len(parts) == 1 else box["label"])
        if len(parts) == 1 and start and parts[0].name.startswith(start) and parts[0].name != start:
            box["label"], box["resource"]["name"] = parts[0].name.removeprefix(start), parts[0].name
        nodes.append({"id": names[key], **box, "pos": dict(zip("xy", places[key], strict=True))})
    if regions := frames({names[key]: zone for key, zone in zones.items()}):
        graph["regions"] = regions
    kinds = {key: parts[0].sort for key, parts in groups.items()}
    edges = [_wire(names[start], names[end], how, kinds[start], kinds[end]) for (start, end), how in sorted(wires.items())]
    return {"graph": graph, "nodes": nodes, "edges": edges}


def box_of(picture, part):
    """
    Find the box of a part.

    Parameters
    ----------
    picture : dict
        The picture of its platform.
    part : parts.Part
        The part.

    Returns
    -------
    str
        The box's id. It can stand for other parts too.
    """
    line = f"{part.file}:{part.line}"
    for box in picture["nodes"]:
        about = box["resource"]
        if about.get("address") == part.address or {"name": part.name, "at": line} in about.get("all", ()):
            return box["id"]
    raise KeyError(part.address)


def _common_start(names):
    """
    Find what many names begin with, such as the app's name and the environment.

    Parameters
    ----------
    names : list of str
        The names of all parts.

    Returns
    -------
    str
        The longest start of at least three names, and of `SHARE` of them. It ends in ``-`` or ``_``. Empty when there is none.
    """
    starts = [name[: at + 1] for name in names for at, letter in enumerate(name[:-1]) if letter in "-_"]
    common = [start for start in set(starts) if starts.count(start) >= max(3, SHARE * len(names))]
    return max(common, key=lambda start: (len(start), start), default="")


def _groups(parts, matches):
    """
    Decide which parts share a box.

    Parameters
    ----------
    parts : list of parts.Part
        All parts.
    matches : dict of str to match.Match
        The app that a part runs, by the part's address.

    Returns
    -------
    dict of str to list of parts.Part
        The parts of each box, by the part's address or by what they have in common. All secrets share one. The largest groups
        of one sort do too, until there are no more than `MOST` boxes. A part that runs a known app always has its own.
    """
    alike = {}
    for part in parts:
        if part.sort != "secret" and part.address not in matches:
            alike.setdefault((part.sort, part.about, part.network), []).append(part.address)
    shared, boxes = {}, len({"secret" if part.sort == "secret" else part.address for part in parts})
    for key, own in sorted(alike.items(), key=lambda item: (-len(item[1]), item[0])):
        if boxes > MOST and len(own) > 1:
            shared.update(dict.fromkeys(own, "all " + " ".join(key)))
            boxes -= len(own) - 1
    found = {}
    rank = {sort: at for at, sort in enumerate(ORDER)}
    for part in sorted(parts, key=lambda part: (rank.get(part.sort, len(rank)), part.name, part.address)):
        found.setdefault("secret" if part.sort == "secret" else shared.get(part.address, part.address), []).append(part)
    return found


def _box(part, match, app):
    """
    Make the box of a part.

    Parameters
    ----------
    part : parts.Part
        The part.
    match : match.Match or None
        The app that it runs.
    app : dict or None
        That app's box on the System picture.

    Returns
    -------
    dict
        The box, without an id and a place.
    """
    resource = {"sort": part.sort, "about": part.about, "address": part.address, "at": f"{part.file}:{part.line}"}
    resource["says"] = [{"about": fact.about, "says": fact.says, "at": f"{fact.file}:{fact.line}"} for fact in part.facts]
    if programs := [_program(box) for box in part.containers]:
        resource["programs"] = programs
    if isinstance(part.copies, Unknown) or part.copies != 1:
        resource["copies"] = say(part.copies) or "as many as a setting says"
    if not part.made:
        resource["made"] = False
    if match:
        resource["why"] = match.how
        if not match.read:
            resource["unread"] = match.app
    elif part.sort in RUNS and can_run_app(part):
        resource["unmatched"] = True
    box = _look(part, part.name, part.about or part.sort)
    if app:
        box["same_as"] = app["id"]
        if app["label"].lower() not in part.name.lower():
            box["sub"] += f" · {app['label']}"
    return {**box, "resource": resource}


def _shared(parts, title=""):
    """
    Make a box for several parts.

    Parameters
    ----------
    parts : list of parts.Part
        The parts, all of one sort.
    title : str, optional
        What it says. By default what the cloud calls them.

    Returns
    -------
    dict
        The box, without an id and a place.
    """
    first = parts[0]
    box = _look(first, title or first.about or first.sort, "names only" if title else first.sort)
    box["sub"] = f"{len(parts)} · {box['sub']}"
    listed = [{"name": part.name, "at": f"{part.file}:{part.line}"} for part in parts]
    return {**box, "resource": {"sort": first.sort, "about": first.about, "says": [], "all": listed}}


def _look(part, label, sub):
    """
    Choose how a box looks.

    Parameters
    ----------
    part : parts.Part
        A part it stands for.
    label : str
        What it says.
    sub : str
        The line below.

    Returns
    -------
    dict
        Its kind, words and pictogram.
    """
    sort = part.sort
    kind = (
        "service"
        if sort in RUNS
        else "queue"
        if sort in ("queue", "topic")
        else "db"
        if sort in STORES and sort != "bucket"
        else "resource"
    )
    return {"kind": kind, "label": label, "sub": sub, **({"icon": ICONS[sort]} if sort in ICONS else {})}


def _program(container):
    """
    Describe what runs on a part.

    Parameters
    ----------
    container : containers.Container
        A program that is started there.

    Returns
    -------
    dict
        Its image and ports, and the names of its settings. What a setting says stays out, since it can be a password.
    """
    told = {"settings": sorted({one.name for one in container.settings if not one.secret})}
    told["secrets"] = sorted({one.name for one in container.settings if one.secret})
    known = {"name": container.name, "image": say(container.image), "ports": [*container.ports], **told}
    return {key: value for key, value in known.items() if value}


def _wire(start, end, how, before, after):
    """
    Make a wire.

    Parameters
    ----------
    start : str
        The box it leaves.
    end : str
        The box it leads to.
    how : str
        What `parts.Wire` says.
    before : str
        The sort of the first.
    after : str
        The sort of the other.

    Returns
    -------
    dict
        The wire.
    """
    kind = (
        "http_call"
        if before == "way in"
        else "subscribes"
        if before in WORK
        else "emits"
        if after in ("queue", "topic")
        else "call"
    )
    return {"from": start, "to": end, "kind": kind, "source": "static", **({"label": how} if how == "may use" else {})}
