"""WH037: a status whose type is only a text, though the code knows its names."""

import re

from ..facts.seen import Clue
from ..facts.syntax import text, unwrapped
from .boxes import call_box, function_picture
from .clues import clues
from .rule import Hit, Rule
from .states import TEXT, kind_of, named, nearest, shapes, uses

ENOUGH = 3
"""How many names the code has to compare a field with. Fewer may be a few cases of something that has many."""

STATUS = re.compile(r"(status|state|type|kind|mode|phase|stage|level|role|priority|operator)$", re.I)
"""Fields that hold one of a few names. A ``name``, an ``id`` or a ``path`` can be anything."""

WORD = re.compile(r'"[A-Za-z][\w-]*"')
"""A text that can be such a name. ``text/csv`` can't."""


def _look(seen):
    """
    Find the types with a status that is only a text, and what the code does with each status.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each type and the statuses that are only a text. And one for each time a status of a known type is compared or
        set: the type, the field, the value, and the name. The name is None when the code sets anything else.
    """
    for name, fields, line in shapes(seen.root):
        yield Clue("<file>", None, {"shape": name, "loose": [f for f in fields if fields[f] == TEXT and STATUS.search(f)]}, [line])
    for function, node in seen.functions:
        for value, given, sets in uses(node):
            state, value = named(given), unwrapped(value)
            if state is None and not sets:
                continue
            kind, field = kind_of(value, seen.variables)
            if kind and len(kind) == 1 and field and STATUS.search(field):
                data = {"of": kind[0], "field": field, "on": text(value), "state": state, "sets": sets}
                yield Clue(function, None, data, [given.start_point.row + 1])


def _hits(db):
    """
    Show each status that is only a text.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each field, at the first place that compares it.
    """
    seen, shaped, used = clues(db, "WH037"), {}, {}
    for clue in seen:
        if "shape" in clue.data:
            shaped.setdefault(clue.data["shape"], []).append((clue.file, clue.data["loose"], clue.lines[0]))
    for clue in seen:
        places = nearest(shaped.get(clue.data.get("of"), ()), clue.file)
        if len(places) == 1 and clue.data["field"] in places[0][1]:
            used.setdefault((places[0][0], places[0][2], clue.data["of"], clue.data["field"]), []).append(clue)
    for (file, line, owner, field), places in used.items():
        looks = [clue for clue in places if not clue.data["sets"]]
        names = list(dict.fromkeys(clue.data["state"] for clue in looks))
        functions = {clue.node for clue in looks}
        if len(names) < ENOUGH or len(functions) < 2 or not all(WORD.fullmatch(clue.data["state"] or "") for clue in places):
            continue
        first = looks[0]
        at, shown = first.lines[0], ", ".join(names[:6]) + (f" and {len(names) - 6} more" if len(names) > 6 else "")
        picture = function_picture(db, first.node)
        why = [
            f"{owner}.{field} is a string ({file}:{line}), so it can be any text.",
            f"{len(functions)} functions compare it with {len(names)} names: {shown}.",
            "Nothing notices a name that is misspelled, or one that a branch forgets.",
        ]
        marks = [{"line": at, "kind": "cause", "step": 1, "note": "the type allows any text here"}]
        step = f"{first.data['on']} is compared with {first.data['state']}, and its type is string (L{at})"
        yield Hit(picture, [(call_box(picture, at)["id"], step)], why, marks)


RULE = Rule(
    "WH037",
    "Status that can be any text",
    "low",
    (
        "The value may come from outside, with more names than the code knows.",
        "Finds the type by its name. Another one with the same name may be meant.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
