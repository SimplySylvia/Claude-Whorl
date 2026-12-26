"""WH044: code that is willing to wait longer than what it runs on, or what stands before it."""

from ..entries.find import entries
from ..platform.patience import patience
from .boxes import call_box, function_picture
from .clues import clues
from .deployed import deployed, uses_of
from .rule import Hit, Rule
from .waits import CLIENTS, look

ENDS = ("Lambda", "Cloud Functions")
"""What ends the program itself when the time is over, and not only the request."""


def _hits(db):
    """
    Show each time limit that is never reached.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each limit in the code, with the part that gives up first.
    """
    waits = _waits(db)
    found = [(place, app, *limit) for place in deployed(db) for app, limit in _limits(place) if waits]
    if not found:
        return
    uses, asked = uses_of(db), _on_the_way(db)
    for place, app, runner, part, limit in found:
        nodes = uses[app].nodes if app in uses else set()
        for wait in waits:
            if wait.node in nodes and wait.data["ms"] > 1000 * limit.seconds and (part.about in ENDS or wait.node in asked):
                yield _hit(db, place, app, runner, part, limit, wait)


def _limits(place):
    """
    Find what gives up first for each app.

    Parameters
    ----------
    place : deployed.Deployed
        The platform.

    Returns
    -------
    list of tuple of (str, tuple)
        The app's folder, with what runs it, the part that gives up first and its `platform.patience.Patience`. When an app runs on
        several parts, the most patient one counts, since the code may only run there. An app isn't there when nothing is known.
    """
    parts, found = {part.address: part for part in place.platform.parts}, {}
    for address, app in place.runs.items():
        before = [wire.start for wire in place.platform.wires if wire.end == address and wire.how == "sends"]
        chain = [(one, patience(one)) for one in (parts[name] for name in (address, *before) if name in parts)]
        known = [(limit.seconds, number, one, limit) for number, (one, limit) in enumerate(chain) if limit]
        found.setdefault(app, []).append((parts[address], *min(known)[2:]) if known else None)
    return [(app, max(own, key=lambda one: one[2].seconds)) for app, own in sorted(found.items()) if all(own)]


def _waits(db):
    """
    List the time limits in the code.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    list of clues.Kept
        Without the options of calls that lead to something that isn't known to take one.
    """
    clients = {
        (node, number)
        for node, number, package in db.execute("SELECT caller, number, to_name FROM calls WHERE leads = 'package'")
        if CLIENTS.fullmatch(package)
    }
    return [one for one in clues(db, "WH044") if "call" not in one.data or (one.node, one.data["call"]) in clients]


def _on_the_way(db):
    """
    Find the code that a request waits for.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    set of str
        The functions that answer a route, and those that they wait for, all the way down.
    """
    leads = {}
    for caller, node in db.execute("SELECT DISTINCT caller, to_node FROM calls WHERE leads = 'function' AND await = 1"):
        leads.setdefault(caller, []).append(node)
    waiting = [node for entry in entries(db) if entry.kind == "route" for node in (*entry.before, *entry.runs)]
    found = set()
    while waiting:
        node = waiting.pop()
        if node not in found:
            found.add(node)
            waiting += leads.get(node, ())
    return found


def _hit(db, place, app, runner, part, limit, wait):
    """
    Describe one time limit.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    place : deployed.Deployed
        The platform.
    app : str
        The app's folder.
    runner : platform.parts.Part
        What runs the app.
    part : platform.parts.Part
        What gives up first.
    limit : platform.patience.Patience
        When it does.
    wait : clues.Kept
        The limit in the code.

    Returns
    -------
    rule.Hit
        What to report.
    """
    [line], code, asks = wait.lines, function_picture(db, wait.node), _time(wait.data["ms"] / 1000)
    gives = f"gives up after {_time(limit.seconds)}" + (" by default" if limit.source else "")
    path = [(call_box(code, line)["id"], f"{place.names[app]} waits up to {asks} for an answer ({wait.file}:{line})")]
    if part is not runner:
        path.append((place.box(part), f"{part.name} ({part.about}) {gives} ({limit.file}:{limit.line})"))
        path.append((place.box(runner), f"it sends its requests to {runner.name}, which runs {place.names[app]}"))
    else:
        path.append((place.box(part), f"it runs on {part.name}, and {part.about} {gives} ({limit.file}:{limit.line})"))
    ended = (
        f"{part.about} ends the program then, so nothing after the wait runs, not even what handles the failure."
        if part.about in ENDS
        else f"Who asked gets an error then, while {place.names[app]} goes on waiting for nobody."
    )
    why = [f"The limit of {asks} is never reached. {ended}"]
    if limit.source:
        why.append(f"That is how {part.about} works: {limit.source}")
    marks = [
        {"file": limit.file, "line": limit.line, "kind": "cause", "step": 2, "note": gives},
        {"file": wait.file, "line": line, "kind": "cause", "step": 1, "note": f"waits up to {asks}"},
    ]
    picture = {**place.picture, "graph": {**place.picture["graph"], "file": limit.file}}
    return Hit(picture, path, why, marks, "high", f"{wait.node} {asks} {part.address}", code)


def _time(seconds):
    """
    Write a time.

    Parameters
    ----------
    seconds : float
        The time.

    Returns
    -------
    str
        Such as ``90 s`` or ``5 min``.
    """
    return f"{seconds / 60:g} min" if seconds >= 120 and seconds % 60 == 0 else f"{seconds:g} s"


RULE = Rule(
    "WH044",
    "Platform that gives up before the code does",
    "med",
    (
        "The other side may always answer long before either limit.",
        "An answer that is sent bit by bit keeps a load balancer waiting.",
        "The setting may have been changed by hand, in the cloud's own console.",
    ),
    _hits,
    look=look,
)
"""The rule."""
