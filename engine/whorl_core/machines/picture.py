"""Draw what the page shows under States: the list of what acts as a state, and a picture of each."""

from ..layout.contents import drawn_in
from ..layout.sheets import Thing, draw_sheets
from .diagram import draw_machine
from .score import POSSIBLE, SURE, machines
from .vendors import draw_vendors

NAMES = {"useState": "React state", "let": "variable", "loop": "step of a loop", "flags": "flags", "field": "field", "column": "database"}
"""What a person calls each kind."""


def draw_machines(db, functions):
    """
    Draw everything in a repo that acts as a state.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    functions : list of dict
        The pictures of the functions, which the boxes lead to.

    Returns
    -------
    list of dict
        ``graph``, ``nodes`` and ``edges`` of each picture, as graph.json holds them. The surest come first. No picture when
        nothing was found. What Stripe keeps follows the sure ones. A picture of a machine also
        has ``machine``. Only the sure ones have one of their own.
    """
    pictures = {picture["graph"]["id"]: picture for picture in functions}
    found, vendors = machines(db), draw_vendors(db, lambda clue: _place(db, pictures, clue.node, clue.lines[0]))
    if not found and not vendors:
        return []
    sure = sum(machine.score >= SURE for machine in found)
    seed = [f"{sure} state machine{'' if sure == 1 else 's'} (score {SURE} or more)"] if found else []
    seed += [f"{len(found) - sure} possible ({POSSIBLE} to {SURE - 1})"] if len(found) > sure else []
    seed += [f"{len(vendors)} kept by Stripe"] if vendors else []
    graph = {"id": "sm-index", "title": "State machines", "layer": "L0", "kind": "states-index", "seed": " · ".join(seed)}

    def find(use):
        """
        Find the box of a use.

        Parameters
        ----------
        use : carriers.Use
            The place in the code.

        Returns
        -------
        str or None
            As `_place` gives it.
        """
        return _place(db, pictures, use.node, use.line)

    drawn = [machine.score >= SURE and draw_machine(db, machine, pictures, find) for machine in found]
    things = []
    for at, (machine, picture) in enumerate(zip(found, drawn, strict=True)):
        box = _box(db, machine, pictures)
        things.append(Thing(str(at), 0, box | ({"opens": [picture["graph"]["id"]]} if picture else {})))
    kept = [
        Thing(f"v{at}", 0, box | {"opens": [picture["graph"]["id"]]}) for at, (box, picture) in enumerate(vendors)
    ]
    things[sure:sure] = kept
    drawn += [picture for _, picture in vendors]
    sheets = draw_sheets(graph, things, {}, more=("state", "with the same score or a lower one"))
    return [*sheets, *(picture for picture in drawn if picture)]


def _box(db, machine, pictures):
    """
    Describe one machine.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    machine : score.Machine
        The machine.
    pictures : dict of str to dict
        The picture of each function, by its id.

    Returns
    -------
    dict
        Its box, without an id and a place.
    """
    carrier = machine.carrier
    count = f"{len(machine.states)} {'flags' if carrier.kind == 'flags' else 'names' if len(machine.states) > 1 else 'name'}"
    kind = "" if carrier.kind == "flags" else f"{NAMES[carrier.kind]} · "
    box = {"kind": "state", "label": carrier.name, "sub": f"{kind}{count} · score {machine.score}"}
    if machine.score < SURE:
        box["tags"] = ["possible"]
    uses = []
    for use in carrier.uses:
        row = {"at": f"{use.file}:{use.line}", "does": "compares" if use.how == "compares" else "sets"}
        if use.state:
            row["state"] = use.state.strip("\"'`")
        if node := _place(db, pictures, use.node, use.line):
            row["node"] = node
        uses.append(row)
    at = f"{carrier.file}:{carrier.line}"
    box["candidate"] = {"score": machine.score, "why": machine.why, "at": at, "states": machine.states, "uses": uses}
    return box


def _place(db, pictures, function, line):
    """
    Find the box that stands for a line of code.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    pictures : dict of str to dict
        The picture of each function, by its id.
    function : str
        The id of the function that has it.
    line : int
        The line.

    Returns
    -------
    str or None
        The box's id. The function's own box when the line has none. None when the function isn't drawn.
    """
    picture = pictures.get(f"fn-{drawn_in(db, function)}")
    if not picture:
        return None
    return next((box for box in picture["nodes"][1:] if line in box.get("lines", ())), picture["nodes"][0])["id"]
