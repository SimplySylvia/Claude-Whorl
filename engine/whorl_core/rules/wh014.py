"""WH014: apps that ask each other in a circle."""

from ..entries.find import entries
from ..entries.handed import handed_out
from ..join.recursion import groups
from ..system.apps import find_apps
from ..system.asks import asks, draw_rounds
from ..system.uses import find_uses, folders_of, owner_of, settings_texts, shared_out
from .rule import Hit, Rule


def _hits(db):
    """
    Show each circle of apps.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each group of apps that can all reach each other.
    """
    texts = settings_texts(db)
    apps = find_apps(texts, "the app at the top")
    if len(apps) < 2:
        return
    folders, found = folders_of(texts, apps), entries(db)
    work = handed_out(db, found)
    if not _may_have_one(work, folders):
        return
    uses = find_uses(db, folders, texts)
    mine, _ = shared_out([(entry, None) for entry in found], folders, uses)
    asked, names = asks(work, mine, uses), {app.folder: app.name for app in apps}
    for way, picture in draw_rounds(asked, names):
        yield _hit(way, picture, asked, names)


def _may_have_one(work, folders):
    """
    Tell at a glance whether there can be a circle, since following every call of every app takes seconds in a large repo.

    Parameters
    ----------
    work : dict
        What each call hands out, as `entries.handed.handed_out` gives it.
    folders : dict of str to bool
        The folder of every package, and whether it is an app.

    Returns
    -------
    bool
        False when there is none, also when each app may run all the code that is in no app's own folder.
    """
    apps, leads = [folder for folder, is_app in folders.items() if is_app], {}
    for (file, _, _), handed in work.items():
        for entry in (entry for one in handed if one.way == "http_call" for entry in one.picked_up):
            asking, answering = owner_of(file, folders), owner_of(entry.file, folders)
            for app in apps if asking is None else [asking]:
                leads.setdefault(app, set()).update({answering} if answering is not None else apps)
    return bool(groups({app: others - {app} for app, others in leads.items()}))


def _hit(way, picture, asked, names):
    """
    Describe one circle.

    Parameters
    ----------
    way : list of str
        The folders of its apps, in the order they ask.
    picture : dict
        Its picture.
    asked : dict
        As `system.asks.asks` gives it.
    names : dict of str to str
        What each app is called, by its folder.

    Returns
    -------
    rule.Hit
        What to report.
    """
    path, marks = [], []
    for number, (box, app, other) in enumerate(zip(picture["nodes"], way, [*way[1:], way[0]], strict=True), 1):
        file, line, route = asked[app, other][0]
        path.append((box["id"], f"{names[app]} asks {names[other]} for {route} ({file}:{line})"))
        marks.append({"file": file, "line": line, "kind": "cause", "step": number, "note": f"asks {names[other]}"})
    why = [
        f"{len(way)} apps ask each other in a circle, so none of them works while another one is down.",
        "When one of them gets slow, the others wait for it, and it may be waiting for them.",
    ]
    picture["graph"]["file"] = marks[0]["file"]
    return Hit(picture, path, why, marks, "high", "circle")


RULE = Rule(
    "WH014",
    "Apps that ask each other in a circle",
    "med",
    (
        "The requests may never follow each other: one may be for a page, and the one back for a check at the start.",
        "An address that is only known when the code runs may lead to another app than the route it looks like.",
    ),
    _hits,
)
"""The rule."""
