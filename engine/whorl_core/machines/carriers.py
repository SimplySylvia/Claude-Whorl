"""Put together what every file does with one value that may act as a state."""

from typing import NamedTuple

from ..rules.clues import clues
from ..rules.states import TEXT, names_of, nearest
from .look import NOTED_AS

TYPES_FROM = "WH034"
"""The rule whose clues hold the types, and where a field of one is set or compared."""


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
    """

    file: str
    line: int
    node: str
    state: str | None
    how: str


class Carrier(NamedTuple):
    """
    A value that may act as a state.

    Attributes
    ----------
    name : str
        What a person calls it, such as ``Order.status``.
    kind : str
        ``field``, ``useState``, ``let`` or ``flags``.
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
    """

    name: str
    kind: str
    file: str
    line: int
    declared: list
    uses: list
    reads: int = 0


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
        Fields first, and then variables and flags by file.
    """
    types, shaped, places = {}, {}, []
    for clue in clues(db, TYPES_FROM):
        if "type" in clue.data:
            types.setdefault(clue.data["type"], []).append((clue.file, clue.data["gives"], clue.lines[0]))
        elif "shape" in clue.data:
            shaped.setdefault(clue.data["shape"], []).append((clue.file, clue.data["fields"], clue.lines[0]))
        elif clue.data["field"] and len(clue.data["of"]) == 1:
            how = "sets" if clue.data["sets"] else "compares"
            places.append((clue.data["of"][0], clue.data["field"], clue, how))
    others = []
    functions = {(file, name): node for node, file, name in db.execute("SELECT id, file, name FROM nodes")}
    owners = {node: name for (_, name), node in functions.items()}
    for clue in clues(db, NOTED_AS):
        if "field" in clue.data:
            places.append((clue.data["of"], clue.data["field"], clue, "makes"))
        elif "flags" in clue.data:
            others.append(_flags(clue, functions))
        else:
            others.append(_variable(clue, functions, types, owners))
    return [*_fields(places, shaped, types), *others]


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
        use = Use(clue.file, clue.lines[0], clue.node, _fixed(clue.data["state"]), how)
        if use.state or how == "sets":
            found.setdefault((file, line, f"{owner}.{field}", tuple(fields[field])), []).append(use)
    return [
        Carrier(name, "field", file, line, _declared(list(kind), file, types), sorted(uses, key=lambda use: use[:2]))
        for (file, line, name, kind), uses in sorted(found.items())
    ]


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
    for (function, state, sets), line in zip(data["uses"], lines, strict=True):
        if sets or _fixed(state):
            uses.append(Use(clue.file, line, functions[clue.file, function], _fixed(state), "sets" if sets else "compares"))
    owner = owners[clue.node]
    name = data["name"] if owner == "<file>" else f"{owner.rpartition('/')[2]} {data['name']}"
    return Carrier(name, data["how"], clue.file, made, _declared(data["type"], clue.file, types), uses)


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
    return Carrier(name, "flags", clue.file, made, data["flags"], uses, data["reads"])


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
    return found[0] if found and len(found[0]) > 1 else None
