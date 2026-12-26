"""Draw every flow of a repo, and the lists that lead to them."""

from ..entries.find import entries
from ..entries.handed import handed_out
from ..rules.clues import clues
from .draw import Flows, flow_id
from .effects import reaching
from .replies import NOTED_AS
from .steps import Steps


def draw_flows(db, shown_in, drawn):
    """
    Draw every flow.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    shown_in : dict of str to str
        The function whose picture shows each function's code, as `layout.contents.owners` gives it.
    drawn : set of str
        The functions that have a picture.

    Returns
    -------
    list of tuple of (entries.find.Entry, dict)
        Each entry and its picture, in the order of the entries.
    """
    found = entries(db)
    if not found:
        return []
    replies = {}
    for clue in clues(db, NOTED_AS):
        replies.setdefault(clue.node, []).append(clue)
    names = {node: (file, name) for node, file, name in db.execute("SELECT id, file, name FROM nodes")}
    used, ids = {}, []
    for entry in found:
        name = flow_id(entry)
        used[name] = used.get(name, 0) + 1
        ids.append(name if used[name] == 1 else f"{name}~{used[name]}")
    work = handed_out(db, found)
    steps = Steps(db, reaching(db, {one.node for handed in work.values() for one in handed}), replies, work)
    flows = Flows(steps, names, shown_in, drawn, dict(zip(found, ids, strict=True)))
    return [(entry, flows.draw(entry, picture)) for entry, picture in zip(found, ids, strict=True)]
