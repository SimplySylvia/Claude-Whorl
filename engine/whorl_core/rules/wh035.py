"""WH035: code that asks for a status in the database that no code sets."""

import re

from ..data.tables import FIELD, read_enums, read_models
from ..entries.find import TESTS
from ..facts.seen import Clue
from ..facts.syntax import given, text, unwrapped
from ..machines.carriers import carriers
from ..machines.stored import short
from ..system.uses import settings_texts
from .boxes import call_box, function_picture
from .clues import clues
from .objects import fields
from .rule import Hit, Rule
from .slow import chain
from .states import named, uses
from .wh027 import STATUS

SHORTEST = 4
"""How many letters the name of an enum needs to be told from other words."""

MOST = 5
"""How many more places that ask for the status are shown."""


def _look(seen):
    """
    Find the places that ask for one status.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each: ``asks``, the name in double quotes, ``enum``, what the code calls the list it is from, and ``of``, what
        the code calls that which has the status, such as ``order.status``. The enum is None for a name in quotes.
    """
    asked = []
    for function, node in seen.functions:
        asked.extend((function, _called(what), named(other), what) for what, other, is_given in uses(node) if not is_given and other)
    for function, calls in seen.calls.items():
        for _, call in calls:
            asked.extend((function, f"{chain(call)[-2]}.{field}", named(value), value) for field, value in _conditions(call))
    for function, of, state, place in asked:
        if state and STATUS.fullmatch(of.rpartition(".")[2]) and (state[0] == '"' or state[0].isupper()):
            enum = None if state[0] == '"' else state.rpartition(".")[0]
            yield Clue(function, None, {"asks": short(state), "enum": enum, "of": of}, [place.start_point.row + 1])


def _called(what):
    """
    Read the last two names of what is compared.

    Parameters
    ----------
    what : tree_sitter.Node
        Such as ``this.order?.status``.

    Returns
    -------
    str
        ``order.status``. Only ``status`` when nothing with a name has it.
    """
    what = unwrapped(what)
    if what.type != "member_expression":
        return text(what) if what.type == "identifier" else ""
    owner = unwrapped(what.child_by_field_name("object"))
    owner = owner.child_by_field_name("property") if owner.type == "member_expression" else owner
    named_ = f"{text(owner)}." if owner.type in ("identifier", "property_identifier") else ""
    return named_ + text(what.child_by_field_name("property"))


def _conditions(call):
    """
    List what a Prisma call asks of the rows it wants.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    list of tuple of (str, tree_sitter.Node)
        Each field and what it has to be.
    """
    handed = given(call)
    first = unwrapped(handed[0]) if handed and len(chain(call)) > 2 else None
    where = fields(first).get("where") if first is not None and first.type == "object" else None
    return list(fields(where).items()) if where is not None and where.type == "object" else []


def _never_set(db):
    """
    Find the names of enums that no code gives to a row.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    dict of tuple of (str, str) to list of str
        The columns that can have it, by the enum and the name in double quotes. An enum isn't there when a column has it that no
        code is seen to set, or that may get any value.
    """
    texts = settings_texts(db)
    enums, columns = read_enums(texts), {}
    for model, body in read_models(texts).items():
        for line in filter(None, map(FIELD.match, body.splitlines())):
            if line[2] in enums:
                columns.setdefault(line[2], []).append(f"{model}.{line[1]}")
    known = {carrier.name: carrier for carrier in carriers(db) if carrier.kind == "column"} if columns else {}
    found = {}
    for enum, names in columns.items():
        kept = [known.get(name) for name in names]
        if any(one is None or one.handed or any(not use.state for use in one.uses) for one in kept):
            continue
        given_to = {one.start for one in kept} | {use.state for one in kept for use in one.uses}
        found |= {(enum, f'"{name}"'): names for name in enums[enum] if f'"{name}"' not in given_to}
    return found


def _is_about(of, enum, columns):
    """
    Tell whether what the code compares is a column of the schema, by what it is called.

    Parameters
    ----------
    of : str
        Such as ``order.status`` or ``orderStatus``.
    enum : str
        The enum of the column.
    columns : list of str
        The columns that have it.

    Returns
    -------
    bool
        Whether ``of`` has the name of the enum in it, without the last word, or that of a model.
    """
    called = of.lower().replace(".", "")
    stem = re.sub(r"(status|state|stage|phase)$", "", enum.lower())
    return len(stem) >= SHORTEST and stem in called or any(called == column.lower().replace(".", "") for column in columns)


def _hits(db):
    """
    Show each status that is asked for and never set.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each, at the first place that asks for it.
    """
    asks = [clue for clue in clues(db, "WH035") if not TESTS.search(clue.file)]
    never = _never_set(db) if asks else {}
    places = {}
    for clue in asks:
        state, enum = clue.data["asks"], clue.data["enum"]
        for one, columns in never.items():
            if one[1] == state and (enum == one[0] or (enum is None and _is_about(clue.data["of"], one[0], columns))):
                places.setdefault(one, []).append(clue)
    for (enum, state), own in sorted(places.items()):
        first, columns = own[0], " and ".join(never[enum, state])
        line, picture = first.lines[0], function_picture(db, first.node)
        why = [
            f"{enum} in the schema has {state}, and it is what {columns} can be.",
            f"No code gives {state} to a row, so what comes after the question never happens.",
        ]
        if len(own) > 1:
            why.append(f"{len(own)} places ask for it.")
        marks = [{"line": line, "kind": "cause", "step": 1, "note": f"asks for {state}, which nothing sets"}]
        marks += [
            {"file": one.file, "line": one.lines[0], "kind": "effect", "note": f"asks for {state} too"} for one in own[1 : MOST + 1]
        ]
        yield Hit(picture, [(call_box(picture, line)["id"], f"asks for {state} (L{line})")], why, marks, "med", f"{enum}.{state}")


RULE = Rule(
    "WH035",
    "Status that is asked for and never set",
    "low",
    (
        "Another program, a trigger or a person may set it in the database.",
        "Old rows may still have it from when the code did set it.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
