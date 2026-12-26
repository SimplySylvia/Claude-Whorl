"""Find which apps ask each other for something, and the circles they make."""

from ..imports.circles import Step, ways_round
from ..store.ids import place_id


def asks(work, mine, uses):
    """
    Find which apps ask another one for something.

    Parameters
    ----------
    work : dict
        What each call hands out, as `entries.handed.handed_out` gives it.
    mine : dict of str to list of tuple of (entries.find.Entry, dict or None)
        The flows of each app, by its folder.
    uses : dict of str to uses.Uses
        What each app reaches.

    Returns
    -------
    dict of tuple of (str, str) to list of tuple of (str, int, str)
        For each app that asks and the one with the route: the file and the line of each call, and the route.
    """
    routes = {}
    for app, flows in mine.items():
        for entry, _ in flows:
            routes.setdefault(entry, set()).add(app)
    found = {}
    for (file, line, _), handed in sorted(work.items(), key=lambda item: item[0]):
        for one in handed:
            answers = set().union(*(routes.get(entry, ()) for entry in one.picked_up)) if one.way == "http_call" else ()
            for app, about in uses.items() if answers else ():
                if one.node in about.nodes and app not in answers:
                    for other in sorted(answers):
                        found.setdefault((app, other), []).append((file, line, one.to))
    return found


def draw_rounds(asked, names):
    """
    Draw the apps that ask each other in a circle.

    Parameters
    ----------
    asked : dict of tuple of (str, str) to list of tuple of (str, int, str)
        As `asks` gives it.
    names : dict of str to str
        What each app is called, by its folder.

    Returns
    -------
    list of tuple of (list of str, dict)
        The apps of each circle, and its picture. Apps that can all reach each other are one circle, with the shortest way round.
    """
    leads = {}
    for (app, other), calls in asked.items():
        leads.setdefault(app, {})[other] = Step(app, other, "later", calls[0][1])
    return [([step.file for step in circle.way], _draw(circle, asked, names)) for circle in ways_round(leads)]


def _draw(circle, asked, names):
    """
    Draw one circle.

    Parameters
    ----------
    circle : imports.circles.Circle
        The circle, with an app's folder where that of files has a file.
    asked : dict
        As in `draw_rounds`.
    names : dict of str to str
        As in `draw_rounds`.

    Returns
    -------
    dict
        ``graph``, ``nodes`` and ``edges``, as graph.json holds them. The apps go to the right and come back in a second row.
    """
    apps = [step.file for step in circle.way]
    name, half = f"apps-{place_id(' '.join(apps))}", (len(apps) + 1) // 2
    title = f"{', '.join(names[app] for app in apps[:-1])} and {names[apps[-1]]}"
    note = "each arrow is a request, and each app waits for the next"
    graph = {"id": name, "title": title, "layer": "L0", "kind": "system", "note": note}
    nodes, edges = [], []
    for at, step in enumerate(circle.way):
        file, line, route = asked[step.file, step.to][0]
        place = {"x": at, "y": 0} if at < half else {"x": len(apps) - 1 - at, "y": 1}
        box = {"id": f"{name}#{at + 1}", "kind": "service", "label": names[step.file], "sub": step.file.rstrip("/") or "."}
        nodes.append({**box, "file": file, "lines": [line], "pos": place})
        end = f"{name}#{(at + 1) % len(apps) + 1}"
        edges.append({"from": box["id"], "to": end, "kind": "http_call", "source": "static", "label": route})
    return {"graph": graph, "nodes": nodes, "edges": edges}
