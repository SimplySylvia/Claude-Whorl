"""Read which columns of a table an index can find a row by."""

import re
from typing import NamedTuple

from .tables import FIELD, GROUP, read_models

MYSQL = re.compile(r"^\s*provider\s*=\s*\"mysql\"", re.M)
"""A database that makes an index for each key of another table by itself."""

NO_KEYS = re.compile(r"^\s*relationMode\s*=\s*\"prisma\"", re.M)
"""A schema whose links between tables the database doesn't know of."""

HOLDS = re.compile(r"@relation\([^)]*\bfields:\s*\[\s*(\w+)")
"""The first column of the key that a relation holds."""

ONE = re.compile(r"(?<!@)@(id|unique)\b")
"""A column with an index of its own."""


class Keys(NamedTuple):
    """
    How the rows of a table can be found.

    Attributes
    ----------
    table : str
        The table.
    columns : dict of str to str
        The type of each column, by what the code calls it. A list ends in ``[]``.
    first : frozenset of str
        The columns that an index starts with. An index over two columns doesn't help who only knows the second.
    """

    table: str
    columns: dict
    first: frozenset


def read_keys(texts):
    """
    Read the columns and indexes of every table in the Prisma schemas of a repo.

    Parameters
    ----------
    texts : dict of str to str
        What the settings files hold, by path.

    Returns
    -------
    dict of str to Keys
        By what the Prisma client calls the table, such as ``orderItem``.
    """
    models = read_models(texts)
    schemas = "\n".join(texts[path] for path in sorted(texts) if path.endswith(".prisma"))
    makes_its_own = bool(MYSQL.search(schemas)) and not NO_KEYS.search(schemas)
    return {name[:1].lower() + name[1:]: _keys(name, body, models, makes_its_own) for name, body in models.items()}


def _keys(name, body, models, makes_its_own):
    """
    Read one model.

    Parameters
    ----------
    name : str
        Its name.
    body : str
        What it says.
    models : dict of str to str
        All models. A field that has one of them as its type is no column.
    makes_its_own : bool
        Whether the database makes an index for each key of another table.

    Returns
    -------
    Keys
        Its columns and indexes.
    """
    columns, first = {}, set()
    for line in body.splitlines():
        if group := GROUP.match(line):
            if group[2]:
                first.add(re.split(r"[,(]", group[2])[0].strip())
        elif field := FIELD.match(line):
            column, kind, many, about = field.groups()
            if kind not in models:
                columns[column] = kind + (many if many == "[]" else "")
                first |= {column} if ONE.search(about) else set()
            elif makes_its_own and (held := HOLDS.search(about)):
                first.add(held[1])
    return Keys(name, columns, frozenset(first))
