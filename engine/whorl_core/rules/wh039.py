"""WH039: a status that is set without the time that goes with it."""

import re

from ..data.tables import read_models
from ..entries.find import TESTS
from ..facts.seen import Clue
from ..facts.syntax import given, text, unwrapped
from ..machines.carriers import SEEDS
from ..machines.diagram import plain
from ..machines.stored import INSERT, written
from ..system.uses import settings_texts
from .boxes import call_box, function_picture
from .clues import clues
from .objects import fields
from .rule import Hit, Rule
from .wh027 import SQL

TIME = re.compile(r"(\w+?)_?at", re.I)
"""A field for the time when something happened, such as ``signedAt``, and what happened."""

EMPTY = ("null", "undefined")
"""What a field is set to when it gets no time."""

FILLED = re.compile(r"@default|@updatedAt|@db\.Generated")
"""What the schema says of a time that the database sets by itself."""


def _look(seen):
    """
    Find each status that is set in the database, with the times that are set with it.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each: the ``table``, the ``field``, the ``state``, and the ``times`` that get a value. ``names`` has all fields
        that the call names, or is None when some of them come from elsewhere.
    """
    for function, calls in seen.calls.items():
        for _, call in calls:
            for table, field, state, *_ in written(call):
                if state:
                    times, names = _times(unwrapped(given(call)[0]))
                    data = {"table": table, "field": field, "state": state, "times": times, "names": names}
                    yield Clue(function, None, data, [call.start_point.row + 1])


def _times(first):
    """
    List the times that a call sets, and all that it names.

    Parameters
    ----------
    first : tree_sitter.Node
        What the call is given: an object for Prisma, or SQL.

    Returns
    -------
    list of str
        The fields for a time that get a value.
    list of str or None
        The fields for a time that it names anywhere. None when a part of the call comes from elsewhere.
    """
    code = text(first)
    if first.type != "object":
        made = INSERT.match(code) or SQL.match(code)
        names = [name for name in re.findall(r"\b\w+\b", code) if TIME.fullmatch(name)]
        sets = re.findall(r"\b(\w+)\"?\s*=\s*(?!null)", made[2], re.I) if made and not INSERT.match(code) else names
        return [name for name in names if name in sets], None if "${" in code else names
    times, names, waiting = [], [], [first]
    is_open = False
    while waiting:
        node = waiting.pop()
        is_open |= node.type == "spread_element"
        for name, value in fields(node).items() if node.type == "object" else ():
            if TIME.fullmatch(name):
                names.append(name)
                times += [] if text(value) in EMPTY or value.type == "object" else [name]
            is_open |= name in ("data", "create", "update", "where") and value.type not in ("object", "array")
        waiting.extend(reversed(node.named_children))
    return times, None if is_open else names


def _says(name):
    """
    Read a name so that a status and its time are the same.

    Parameters
    ----------
    name : str
        Such as ``IN_REVIEW``.

    Returns
    -------
    str
        ``inreview``.
    """
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _hits(db):
    """
    Show the places that set a status and leave its time as it was.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each, when another place sets both.
    """
    seen = [clue for clue in clues(db, "WH039") if not TESTS.search(clue.file) and not SEEDS.search(clue.file)]
    both = {}
    for clue in seen:
        for time in clue.data["times"]:
            if _says(TIME.fullmatch(time)[1]) == _says(plain(clue.data["state"])):
                both.setdefault((clue.data["table"].lower(), clue.data["field"], clue.data["state"]), (time, clue))
    models = {name.lower(): body for name, body in read_models(settings_texts(db)).items()} if both else {}
    for clue in seen:
        table, field, state, names = (clue.data[part] for part in ("table", "field", "state", "names"))
        time, other = both.get((table.lower(), field, state), (None, None))
        if time is None or names is None or time in names:
            continue
        line = re.search(rf"^\s*{time}\s.*$", models.get(table.lower(), ""), re.M)
        if not (line and FILLED.search(line[0])):
            yield _hit(db, clue, time, other)


def _hit(db, clue, time, other):
    """
    Describe one.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    clue : clues.Kept
        The place that sets only the status.
    time : str
        The field that it leaves alone.
    other : clues.Kept
        A place that sets both.

    Returns
    -------
    rule.Hit
        What to report.
    """
    picture, [line], [there] = function_picture(db, clue.node), clue.lines, other.lines
    becomes, table = plain(clue.data["state"]), clue.data["table"]
    why = [
        f"This sets {clue.data['field']} of {table} to {becomes} and leaves {time} as it was.",
        f"{other.file}:{there} sets both.",
    ]
    marks = [
        {"line": line, "kind": "cause", "step": 1, "note": f"sets {becomes}, not {time}"},
        {"file": other.file, "line": there, "kind": "effect", "note": f"sets {time} too"},
    ]
    return Hit(picture, [(call_box(picture, line)["id"], f"{table} becomes {becomes}, without {time} (L{line})")], why, marks, "med")


RULE = Rule(
    "WH039",
    "Status that is set without its time",
    "low",
    (
        "The time may have been set earlier, when the row got this status the first time.",
        "It may be empty on purpose for these rows.",
        "A trigger in the database may set it.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
