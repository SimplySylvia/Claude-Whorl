"""Draw every flow of a repo, and the lists that lead to them."""

from ..layout.words import call_label
from ..rules.clues import clues
from .draw import Flows, flow_id
from .effects import reaching
from .replies import NOTED_AS
from .steps import Steps


def draw_flows(db, found, work, shown_in, drawn):
    """
    Draw every flow.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    found : list of entries.find.Entry
        Where work enters.
    work : dict
        What each call hands out, as `entries.handed.handed_out` gives it.
    shown_in : dict of str to str
        The function whose picture shows each function's code, as `layout.contents.owners` gives it.
    drawn : set of str
        The functions that have a picture.

    Returns
    -------
    list of tuple of (entries.find.Entry, dict)
        Each entry and its picture, in the order of the entries.
    """
    if not found:
        return []
    replies = {}
    for clue in clues(db, NOTED_AS):
        replies.setdefault(clue.node, []).append(clue)
    names = {node: (file, name) for node, file, name in db.execute("SELECT id, file, name FROM nodes")}
    ids = flow_ids(found)
    steps = Steps(db, reaching(db, {one.node for handed in work.values() for one in handed}), replies, work)
    flows = Flows(steps, names, shown_in, drawn, dict(zip(found, ids, strict=True)))
    return [(entry, flows.draw(entry, picture)) for entry, picture in zip(found, ids, strict=True)]


def flow_ids(found):
    """
    Name the picture of each flow.

    Parameters
    ----------
    found : list of entries.find.Entry
        Where work enters.

    Returns
    -------
    list of str
        The ids, in the order of the entries. No two are the same.
    """
    used, ids = {}, []
    for entry in found:
        name = flow_id(entry)
        used[name] = used.get(name, 0) + 1
        ids.append(name if used[name] == 1 else f"{name}~{used[name]}")
    return ids


def lead_on(functions, flows, work):
    """
    Let the calls on the pictures of functions open the flows that go on with their work.

    Parameters
    ----------
    functions : list of dict
        The pictures of the functions, which are changed.
    flows : list of tuple of (entries.find.Entry, dict)
        Every place where work enters, and its picture.
    work : dict
        What each call hands out, as `entries.handed.handed_out` gives it.
    """
    pictures, leads = {entry: picture["graph"]["id"] for entry, picture in flows}, {}
    for (file, line, name), handed in work.items():
        opens = [pictures[entry] for one in handed for entry in one.picked_up]
        leads.setdefault(file, {}).setdefault((line, call_label(name, "call")), []).extend(opens)
    for picture in functions:
        if mine := leads.get(picture["graph"]["file"]):
            for box in picture["nodes"]:
                opens = [one for line in box.get("lines", ()) for one in mine.get((line, box["label"]), ())]
                if opens:
                    box["opens"] = list(dict.fromkeys([*box.get("opens", ()), *opens]))
