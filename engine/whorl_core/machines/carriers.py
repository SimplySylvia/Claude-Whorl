"""Put together what every file does with one value that may act as a state."""

import re
from typing import NamedTuple

from ..entries.find import TESTS
from ..data.tables import read_enums, read_models, stored_name
from ..rules.clues import clues
from ..rules.states import TEXT, names_of, nearest
from ..system.uses import settings_texts
from .look import NOTED_AS

TYPES_FROM = "WH034"
"""The rule whose clues hold the types."""


SEEDS = re.compile(r"(^|/)seeds?(/|[-.\w]*\.\w+$)", re.I)
"""Files that fill an empty database. What they set is no step of the app."""


class Use(NamedTuple):
    """
    One place that sets a value or compares it.

    Attributes
    ----------
    file : str
        The file.
    line : int
        The line.
    node : str
        The function's id.
    state : str or None
        The name, as the code has it. None when it is set to anything else.
    how : str
        ``sets``, ``makes`` for a value in a new object, or ``compares``.
    only : tuple of str or None
        For a use that sets it: the names that it can have just before. None when the function doesn't say.
    never : tuple of str
        The names that it can't have just before.
    picks : bool
        For a status in the database: whether the query itself may leave a row alone that somebody else changed in the meantime.
    """

    file: str
    line: int
    node: str
    state: str | None
    how: str
    only: tuple = None
    never: tuple = ()
    picks: bool = False


class Carrier(NamedTuple):
    """
    A value that may act as a state.

    Attributes
    ----------
    name : str
        What a person calls it, such as ``Order.status``.
    kind : str
        ``field``, ``column`` for a field in the database, ``useState``, ``let``, ``loop`` for a variable that says
        what the next turn of a loop does, or ``flags``.
    file : str
        Where it is made.
    line : int
        The line.
    declared : list of str or None
        The names that its type gives, or the flags. None when the type is only a text.
    uses : list of Use
        What the code does with it, by file and line.
    reads : int
        How many conditions read two of its flags or more. 0 for anything else.
    asks : int
        How many read one of its flags by itself.
    start : str or None
        What the database makes it for a new row, unless the code says otherwise.
    handed : bool
        Whether other code gets what sets it, and can set it to anything.
    """

    name: str
    kind: str
    file: str
    line: int
    declared: list
    uses: list
    reads: int = 0
    asks: int = 0
    start: str = None
    handed: bool = False


def carriers(db):
    """
    List every value that may act as a state.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    list of Carrier
        Fields first, and then variables and flags by file. What tests do isn't counted, nor what fills an empty database.
    """
    types, shaped, places, stored = {}, {}, [], {}
    for clue in clues(db, TYPES_FROM):
        if "type" in clue.data:
            types.setdefault(clue.data["type"], []).append((clue.file, clue.data["gives"], clue.lines[0]))
        elif "shape" in clue.data:
            shaped.setdefault(clue.data["shape"], []).append((clue.file, clue.data["fields"], clue.lines[0]))
    others, unseen = [], []
    functions = {(file, name): node for node, file, name in db.execute("SELECT id, file, name FROM nodes")}
    owners = {node: name for (_, name), node in functions.items()}
    for clue in clues(db, NOTED_AS):
        if TESTS.search(clue.file) or SEEDS.search(clue.file) or "vendor" in clue.data:
            continue
        if "unseen" in clue.data:
            unseen.append((clue.data["table"], clue.data["unseen"]))
        elif "table" in clue.data:
            stored.setdefault((clue.data["table"], clue.data["field"]), []).append(clue)
        elif "field" in clue.data:
            places.append((clue.data["of"], clue.data["field"], clue, clue.data.get("how", "makes")))
        elif "flags" in clue.data:
            others.append(_flags(clue, functions))
        else:
            others.append(_variable(clue, functions, types, owners))
    found = [*_fields(places, shaped, types), *_columns(stored, unseen, settings_texts(db)), *others]
    return [_with_its_type(carrier) for carrier in found]


def _with_its_type(carrier):
    """
    Take away a type that is another one with the same name.

    Parameters
    ----------
    carrier : Carrier
        The value.

    Returns
    -------
    Carrier
        The value, without the names of its type when the code uses other names and none of those.
    """
    used = {use.state for use in carrier.uses if use.state}
    if carrier.kind == "flags" or not carrier.declared or not used or used & set(carrier.declared):
        return carrier
    return carrier._replace(declared=None)


def _fields(places, shaped, types):
    """
    Put together the uses of each field.

    Parameters
    ----------
    places : list of tuple of (str, str, clues.Kept, str)
        The type, the field, where it is used, and how.
    shaped, types : dict of str to list of tuple
        Every type with fields, and every type with names, by its name.

    Returns
    -------
    list of Carrier
        One for each field, by the type's file and name.
    """
    found = {}
    for owner, field, clue, how in places:
        made = nearest(shaped.get(owner, ()), clue.file)
        if len(made) != 1 or field not in made[0][1]:
            continue
        file, fields, line = made[0]
        use = _use(clue, how)
        if use.state or how == "sets":
            found.setdefault((file, line, f"{owner}.{field}", tuple(fields[field])), []).append(use)
    return [
        Carrier(name, "field", file, line, _declared(list(kind), file, types), sorted(uses, key=lambda use: use[:2]))
        for (file, line, name, kind), uses in sorted(found.items())
    ]


def _use(clue, how):
    """
    Read a use of a field.

    Parameters
    ----------
    clue : clues.Kept
        What `look.look` noted of it.
    how : str
        What it does.

    Returns
    -------
    Use
        The use.
    """
    return Use(clue.file, clue.lines[0], clue.node, _fixed(clue.data["state"]), how, *_known(clue.data), clue.data.get("picks", False))


def _known(data):
    """
    Read what is known of a value before it is set.

    Parameters
    ----------
    data : dict
        A clue's ``only`` and ``never``.

    Returns
    -------
    tuple of (tuple of str or None, tuple of str)
        As `Use` has them. A name that isn't always the same one says nothing.
    """
    only, never = data.get("only"), data.get("never", ())
    return tuple(only) if only and all(map(_fixed, only)) else None, tuple(filter(_fixed, never))


def _columns(stored, unseen, texts):
    """
    Put together what the code does with each status in the database.

    Parameters
    ----------
    stored : dict of tuple of (str, str) to list of clues.Kept
        The places that set it, by the table and the field as the code has them.
    unseen : list of tuple of (str, str or None)
        What may set more of them, as `stored.unseen` gives it.
    texts : dict of str to str
        What the settings files hold, by path. The Prisma schemas are among them.

    Returns
    -------
    list of Carrier
        One for each field, by name. A model that both Prisma and SQL change is one.
    """
    models, enums, found = read_models(texts), read_enums(texts), {}
    names = {name.lower(): name for name in models} | {stored_name(name, body).lower(): name for name, body in models.items()}
    handed = set()
    for table, field in unseen:
        table = names.get(table.lower(), table)
        leads = re.search(rf"^\s*{field}\s+(\w+)", models.get(table, ""), re.M) if field else None
        handed.add(leads[1] if leads else table)
    for (table, field), clues_of in stored.items():
        found.setdefault((names.get(table.lower(), table), field), []).extend(clues_of)
    carriers_ = []
    for (table, field), clues_of in sorted(found.items()):
        uses = sorted((_use(clue, clue.data["how"]) for clue in clues_of), key=lambda use: use[:2])
        line = re.search(rf"^\s*{field}\s+(\w+)(.*)$", models.get(table, ""), re.M)
        declared = [f'"{name}"' for name in enums.get(line[1], ())] if line else []
        start = line and re.search(r"@default\(\s*\"?(\w+)\"?\s*\)", line[2])
        start = start and f'"{start[1]}"'
        place = (uses[0].file, uses[0].line)
        carriers_.append(Carrier(f"{table}.{field}", "column", *place, declared or None, uses, 0, 0, start, table in handed))
    return carriers_


def _variable(clue, functions, types, owners):
    """
    Read a variable.

    Parameters
    ----------
    clue : clues.Kept
        What `look.look` noted of it.
    functions : dict of tuple of (str, str) to str
        The id of each function, by its file and name.
    types : dict of str to list of tuple
        Every type with names, by its name.
    owners : dict of str to str
        The name of each function, by its id.

    Returns
    -------
    Carrier
        The variable. What it starts as is its first use.
    """
    data, [made, *lines] = clue.data, clue.lines
    uses = [Use(clue.file, made, clue.node, data["start"], "makes")] if _fixed(data["start"]) else []
    for (function, state, sets, known), line in zip(data["uses"], lines, strict=True):
        if sets or _fixed(state):
            uses.append(Use(clue.file, line, functions[clue.file, function], _fixed(state), "sets" if sets else "compares", *_known(known)))
    owner = owners[clue.node]
    name = data["name"] if owner == "<file>" else f"{owner.rpartition('/')[2]} {data['name']}"
    return Carrier(name, data["how"], clue.file, made, _declared(data["type"], clue.file, types), uses, handed=data.get("handed", False))


def _flags(clue, functions):
    """
    Read a group of flags.

    Parameters
    ----------
    clue : clues.Kept
        What `look.look` noted of it.
    functions : dict of tuple of (str, str) to str
        The id of each function, by its file and name.

    Returns
    -------
    Carrier
        The flags. The name of a use is what it sets them to, such as ``open on, busy off``.
    """
    data, [made, *lines] = clue.data, clue.lines
    uses = []
    for (function, values), line in zip(data["sites"], lines, strict=True):
        state = ", ".join(f"{flag} {'on' if on else 'off'}" for flag, on in values.items())
        uses.append(Use(clue.file, line, functions[clue.file, function], state, "sets"))
    name = f"{data['owner'].rpartition('/')[2]} flags"
    return Carrier(name, "flags", clue.file, made, data["flags"], uses, data["reads"], data["asks"])


def _fixed(state):
    """
    Keep a name only when it is always the same one.

    Parameters
    ----------
    state : str or None
        What the code has in the place of a name.

    Returns
    -------
    str or None
        The name, for ``"paid"`` and for ``Status.PAID``. None for a value read from something else, such as ``tab.key``.
    """
    return state if state and (state[0] in "\"'`" or state[0].isupper()) else None


def _declared(kind, file, types):
    """
    List the names that a type gives.

    Parameters
    ----------
    kind : list of str
        The type, as `rules.states.parts` gives it.
    file : str
        The file that has it.
    types : dict of str to list of tuple
        Every type with names, by its name.

    Returns
    -------
    list of str or None
        The names. None when it is only a text, or isn't sure.
    """
    found = None if kind == TEXT else names_of(kind, file, types)
    members = nearest(types.get(kind[0], ()), file) if len(kind) == 1 else ()
    if not found and len(members) == 1 and isinstance(members[0][1], list):  # an enum, whose names aren't texts
        return members[0][1] if len(members[0][1]) > 1 else None
    return found[0] if found and len(found[0]) > 1 else None
