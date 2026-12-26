"""Find where the code sets a status in the database, with Prisma or with SQL."""

import re

from ..facts.syntax import given, text, unwrapped
from ..rules.objects import fields
from ..rules.slow import chain
from ..rules.states import named
from ..rules.wh027 import SETS, SQL, STATUS
from .before import NOTHING, Before, Value, before

MAKES = ("create", "createMany", "createManyAndReturn")
"""The methods of a Prisma model that make rows."""

INSERT = re.compile(r"[\"'`(]\s*insert\s+into\s+[\"\w.]*?\"?(\w+)\"?\s*\(([^()]*)\)\s*values\s*\(([^()]*)\)", re.I | re.S)
"""SQL that makes a row: the table, the columns and what they get. One with a call among them isn't read."""

IN_ONE = re.compile(r"tx|trx|transaction", re.I)
"""Names of a transaction."""

NESTS = {"create", "createMany", "connectOrCreate", "update", "updateMany", "upsert"}
"""What a field of a Prisma write says when it changes the rows of another model."""

HELD = re.compile(r"version|revision|updated_?at|lock|claim|attempt|lease", re.I)
"""Fields that a condition names to change a row only while it is as it was read."""

SET = re.compile(rf"\"?\b({STATUS.pattern})\"?\s*=\s*('[\w-]+'|[^,\s]+)", re.I)
"""A status that SQL sets, and to what."""


def stored(call, function):
    """
    Find what a call does to a status in the database.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.
    function : tree_sitter.Node
        The function that it is in.

    Yields
    ------
    tuple of (str, str, str or None, bool, Before, bool)
        The table, the field, the name it gets in double quotes, whether the row is new, and what is known of the status before.
        The name is None when it is anything else. Last, whether the call itself may leave a row alone that somebody else changed
        in the meantime.
    """
    for table, field, state, makes, asks in _written(call):
        known = NOTHING if makes else asks.both(_in_code(call, function, (table, field)))
        yield table, field, state, makes, known, not makes and _picks(call, field)


def _picks(call, field):
    """
    Tell whether the condition of a call may leave a row alone that was changed since the code read it.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.
    field : str
        The status that it sets.

    Returns
    -------
    bool
        True when the condition names the status, a version, a lock or a time of change, or when part of it comes from elsewhere.
        Also for a call in a transaction, where an earlier step may hold the row.
    """
    if any(IN_ONE.fullmatch(name) for name in chain(call)):
        return True
    first = unwrapped(given(call)[0])
    if first.type != "object":
        sql = SQL.match(text(first))
        return sql is None or bool(re.search(rf"\b{field}\b|\b(and|or|where)\s*\$\{{|{HELD.pattern}", f"where {sql[3]}", re.I))
    where = fields(first).get("where")
    if where is None or where.type != "object" or any(part.type == "spread_element" for part in where.named_children):
        return True
    return re.search(rf"\b{field}\b|{HELD.pattern}", text(where), re.I) is not None


def unseen(call):
    """
    Find where a call may set a status that `stored` doesn't see.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Yields
    ------
    tuple of (str, str or None)
        The table, and the field that leads to the table whose rows it changes. The field is None when it is the table itself, as in
        ``prisma.order.update({ where, data })``.
    """
    names, handed = chain(call), given(call)
    first = unwrapped(handed[0]) if handed else None
    if first is None or len(names) < 3 or names[-1] not in (*SETS, *MAKES, "upsert"):
        return
    table, parts = names[-2], fields(first) if first.type == "object" else {}
    rows = [parts[part] for part in ("data", "create", "update") if part in parts]
    if not rows or any(part.type == "spread_element" for part in first.named_children):
        yield table, None
    for made in rows:
        for row in made.named_children if made.type == "array" else [made]:
            row = unwrapped(row)
            if row.type != "object" or any(part.type == "spread_element" for part in row.named_children):
                yield table, None
            for field, value in fields(row).items() if row.type == "object" else ():
                if value.type == "object" and NESTS & set(fields(value)):
                    yield table, field


def _in_code(call, function, status):
    """
    Find what the function knows of a status when it makes a call.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.
    function : tree_sitter.Node
        The function.
    status : tuple of (str, str)
        The table and the field.

    Returns
    -------
    Before
        What its conditions say, about any value with a field of this name.
    """
    table, field = status

    def is_it(node):
        """
        Tell whether some code is the status.

        Parameters
        ----------
        node : tree_sitter.Node
            The code.

        Returns
        -------
        bool
            Whether it is ``order.status`` or ``status``.
        """
        name = node.child_by_field_name("property") if node.type == "member_expression" else node
        return name.type in ("identifier", "property_identifier") and text(name).lower() == field.lower()

    def after(other):
        """
        Read an earlier call.

        Parameters
        ----------
        other : tree_sitter.Node
            The call.

        Returns
        -------
        Before or None
            What it sets the status to, when it is sure to be the same row. Nothing is known when it may be. None when the call
            leaves the status alone.
        """
        states = [state for there, name, state, *_ in _written(other) if (there, name) == (table, field)]
        if not states:
            return None
        return Before(frozenset(states)) if None not in states and _row(other) and _row(other) == _row(call) else NOTHING

    known = before(call, function, Value(is_it, after, lasts=True))
    return Before(*(None if part is None else frozenset(short(name) for name in part) for part in known))


def _row(call):
    """
    Say which row a Prisma call is about.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    str
        The code of its ``id``. Empty when it has none.
    """
    handed = given(call)
    first = unwrapped(handed[0]) if handed else None
    where = fields(first).get("where") if first is not None and first.type == "object" else None
    row = fields(where).get("id") if where is not None and where.type == "object" else None
    return "" if row is None else text(row)


def _written(call):
    """
    Read what one call sets.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    list of tuple of (str, str, str or None, bool, Before)
        As `stored` has it, with only what the call itself says of the status before.
    """
    names, handed = chain(call), given(call)
    if not handed:
        return []
    first = unwrapped(handed[0])
    if len(names) > 2 and first.type == "object":
        return list(_in_prisma(names, fields(first)))
    return list(_in_sql(text(first))) if first.type in ("string", "template_string") else []


def short(name):
    """
    Write a name as the database has it.

    Parameters
    ----------
    name : str
        Such as ``"PAID"`` or ``OrderStatus.PAID``.

    Returns
    -------
    str
        ``"PAID"`` for both.
    """
    return name if name.startswith('"') else f'"{name.rpartition(".")[2]}"'


def _in_prisma(names, parts):
    """
    Read a call of a Prisma model.

    Parameters
    ----------
    names : list of str
        The names that lead to it, such as ``prisma``, ``order`` and ``update``.
    parts : dict of str to tree_sitter.Node
        What it is given.

    Yields
    ------
    tuple of (str, str, str or None, bool, Before)
        As `stored` has it, with what the condition of the call itself says.
    """
    table, does = names[-2:]
    written = [(part, makes) for part, makes in (("data", does in MAKES), ("create", True), ("update", False)) if part in parts]
    if does not in (*SETS, *MAKES, "upsert") or (does == "upsert") != ("create" in parts):
        return
    where = parts.get("where")
    asks = fields(where) if where is not None and where.type == "object" else {}
    for part, makes in written:
        made = parts[part]
        rows = [unwrapped(row) for row in made.named_children] if made.type == "array" else [made]
        for row in rows:
            for field, value in fields(row).items() if row.type == "object" else ():
                if STATUS.fullmatch(field):
                    state = named(value)
                    state = short(state) if state and (state[0] == '"' or state[0].isupper()) else None
                    yield table, field, state, makes, _asked(asks[field]) if field in asks else NOTHING


def _asked(value):
    """
    Read what a Prisma condition says about a status.

    Parameters
    ----------
    value : tree_sitter.Node
        What the field is compared with.

    Returns
    -------
    Before
        For a name, ``{ in: […] }``, ``{ notIn: […] }``, ``{ equals: … }`` and ``{ not: … }``. Nothing for others.
    """
    options = fields(value) if value.type == "object" else {"equals": value}
    known = NOTHING
    for option, told in options.items():
        listed = [part for part in told.named_children if part.type != "comment"] if told.type == "array" else [told]
        names = [named(part) for part in listed]
        if names and None not in names and option in ("equals", "in", "not", "notIn"):
            names = frozenset(short(name) for name in names)
            known = known.both(Before(names) if option in ("equals", "in") else Before(None, names))
    return known


def _in_sql(code):
    """
    Read SQL.

    Parameters
    ----------
    code : str
        A text of the code, with its quotes.

    Yields
    ------
    tuple of (str, str, str or None, bool, Before)
        As `stored` has it.
    """
    if made := INSERT.match(code):
        columns = [column.strip().strip('"') for column in made[2].split(",")]
        values = [value.strip() for value in made[3].split(",")]
        for column, value in zip(columns, values, strict=False):
            if STATUS.fullmatch(column) and len(columns) == len(values):
                yield made[1], column, _quoted(value), True, NOTHING
    if sets := SQL.match(code):
        for field, value in SET.findall(sets[2]):
            yield sets[1], field, _quoted(value), False, _asked_in_sql(sets[3], field)


def _quoted(value):
    """
    Read a value in SQL as a name.

    Parameters
    ----------
    value : str
        The value.

    Returns
    -------
    str or None
        In double quotes. None when it isn't a text.
    """
    return f'"{value[1:-1]}"' if re.fullmatch(r"'[\w-]+'", value) else None


def _asked_in_sql(where, field):
    """
    Read what a condition in SQL says about a status.

    Parameters
    ----------
    where : str
        The condition.
    field : str
        The field.

    Returns
    -------
    Before
        For ``status = 'a'``, ``status in ('a', 'b')`` and their opposites. Nothing when there is an ``or`` in it.
    """
    known = NOTHING
    if re.search(r"\bor\b", where, re.I):
        return known
    asked = re.findall(rf"\b{field}\"?\s*(=|<>|!=|(?:not\s+)?in)\s*('[\w-]+'|\([^()]*\))", where, re.I)
    for sign, told in asked:
        names = [_quoted(part.strip()) for part in told.strip("()").split(",")]
        if None not in names:
            is_one = sign == "=" or sign.lower() == "in"
            known = known.both(Before(frozenset(names)) if is_one else Before(None, frozenset(names)))
    return known
