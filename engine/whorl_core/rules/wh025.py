"""WH025: a query that asks for rows by columns that no index starts with."""

import re

from ..data.keys import read_keys
from ..entries.find import TESTS
from ..facts.seen import Clue
from ..facts.syntax import given, unwrapped
from .boxes import call_box, function_picture
from .clues import clues
from .objects import fields
from .rule import Hit, Rule
from .slow import chain

ASKS = ("findMany", "findFirst", "findFirstOrThrow", "count", "aggregate", "groupBy", "updateMany", "updateManyAndReturn", "deleteMany")
"""The methods of a Prisma model that look for rows by any column. The others need a unique one."""

FINDS = {"equals", "in", "gt", "gte", "lt", "lte", "startsWith"}
"""Conditions that an index can answer."""

MANY_VALUES = ("String", "Int", "BigInt", "DateTime", "Decimal", "Float")
"""Types of columns that tell many rows apart. An index over a true or false or over a few statuses mostly doesn't help."""

NOTHING = ("null", "undefined")
"""What a condition can be handed that asks for the rows without a value, or for nothing."""

BY_HAND = re.compile(r"(^|/)(scripts?|seed\w*|\w*[mM]igrations?)/")
"""Folders with code that a person runs now and then."""

OTHERS = 3
"""How many other places with the same condition are listed."""


def _look(seen):
    """
    Find the queries whose condition is written out.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each query: what is asked, how, the names in the condition, and those of them that an index could answer.
    """
    for function, calls in seen.calls.items():
        for _, call in calls:
            names, handed = chain(call), given(call)
            if len(names) < 3 or names[-1] not in ASKS or not handed:
                continue
            asked = unwrapped(handed[0])
            where = fields(asked).get("where") if asked.type == "object" else None
            if where is None or where.type != "object" or any(part.type == "spread_element" for part in where.named_children):
                continue
            by = fields(where)
            finds = [name for name, value in by.items() if _finds(value)]
            yield Clue(function, None, {"of": names[-2], "does": names[-1], "names": list(by), "by": finds}, [call.start_point.row + 1])


def _finds(value):
    """
    Tell whether an index over a column could answer a condition on it.

    Parameters
    ----------
    value : tree_sitter.Node
        What the column is compared with.

    Returns
    -------
    bool
        False for ``{ not: … }`` and ``{ contains: … }``, which have to look at every row.
    """
    return value.type not in NOTHING and (value.type != "object" or bool(FINDS & set(fields(value))))


def _hits(db):
    """
    Compare the conditions with the indexes.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each table and set of columns, at the first query that asks for them.
    """
    seen = [clue for clue in clues(db, "WH025") if not TESTS.search(clue.file) and not BY_HAND.search(clue.file)]
    tables = read_keys(dict(db.execute("SELECT path, text FROM settings"))) if seen else {}
    places = {}
    for clue in seen:
        keys = tables.get(clue.data["of"])
        if keys and _has_no_index(keys, clue.data):
            places.setdefault((keys.table, tuple(sorted(clue.data["by"]))), []).append(clue)
    for (table, columns), found in places.items():
        first, line = found[0], found[0].lines[0]
        picture, said = function_picture(db, first.node), " and ".join(columns)
        why = [
            f"{first.data['does']} looks for rows of {table} by {said}.",
            f"No index of {table} in the Prisma schema starts with {'that column' if len(columns) == 1 else 'one of those columns'}, "
            "so the database may have to go through the whole table.",
        ]
        if len(found) > 1:
            others = ", ".join(f"{one.file}:{one.lines[0]}" for one in found[1 : OTHERS + 1])
            more = f" and {len(found) - 1 - OTHERS} more" if len(found) - 1 > OTHERS else ""
            why.append(f"The same condition is in {others}{more}.")
        marks = [{"line": line, "kind": "cause", "step": 1, "note": f"no index starts with {said.replace(' and ', ' or ')}"}]
        path = [(call_box(picture, line)["id"], f"asks {table} by {said} (L{line})")]
        yield Hit(picture, path, why, marks, code=f"{table} {' '.join(columns)}")


def _has_no_index(keys, asked):
    """
    Tell whether a query has to go through the whole table.

    Parameters
    ----------
    keys : data.keys.Keys
        The table.
    asked : dict
        What `_look` noted about the query.

    Returns
    -------
    bool
        False also when the condition has something that isn't a column, such as ``OR`` or another table.
    """
    by = asked["by"]
    if any(name not in keys.columns for name in asked["names"]) or keys.first & set(by):
        return False
    return any(keys.columns[name] in MANY_VALUES for name in by)


RULE = Rule(
    "WH025",
    "Query by a column without an index",
    "low",
    (
        "The table may be small, and then an index changes nothing.",
        "The query may run rarely, such as once a night.",
        "An index may have been made by hand, in the database or in a migration, and not be in the schema.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
