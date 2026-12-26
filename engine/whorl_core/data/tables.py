"""Read the tables that the Prisma schemas of a repo describe."""

import re
from typing import NamedTuple

MODEL = re.compile(r"^model\s+(\w+)\s*\{(.*?)^\}", re.M | re.S)
"""One model, which is one table."""

ENUM = re.compile(r"^enum\s+(\w+)\s*\{(.*?)^\}", re.M | re.S)
"""One enum, with the names it allows."""

FIELD = re.compile(r"^\s*(\w+)\s+(\w+)(\[\]|\?)?(.*)$")
"""One line of a model: a name, a type and what is said about it."""

GROUP = re.compile(r"^\s*@@(id|unique|index|map)\(\s*(?:fields:\s*)?(?:\[([^\]]*)\]|(?:name:\s*)?\"([^\"]+)\")")
"""A line about the whole table: an index over some columns, or its name in the database."""

SAID = re.compile(r"@map\(\s*(?:name:\s*)?\"([^\"]+)\"")
"""The name of a column in the database."""

LINKED = re.compile(r"@relation\([^)]*\bfields:")
"""What only the side of a relation has that holds the key."""

INDEXES = {"id": "primary key", "unique": "unique", "index": "index"}
"""How each kind of index is called."""


class Table(NamedTuple):
    """
    A table.

    Attributes
    ----------
    name : str
        How the code calls it, or its name in the database where only SQL names it.
    stored : str
        Its name in the database.
    columns : tuple of str
        Each with its type. Empty when no schema describes it.
    indexes : tuple of str
        Each with its columns.
    refers : tuple of str
        The names of the tables it holds a key of.
    """

    name: str
    stored: str
    columns: tuple = ()
    indexes: tuple = ()
    refers: tuple = ()


def read_tables(texts):
    """
    Read the tables of a repo.

    Parameters
    ----------
    texts : dict of str to str
        What the settings files hold, by path.

    Returns
    -------
    dict of str to Table
        The tables by name, in the order of the schemas. Where two schemas have one of the same name, the first counts.
    """
    models = read_models(texts)
    return {name: _table(name, body, models) for name, body in models.items()}


def read_models(texts):
    """
    Find the models in the Prisma schemas of a repo.

    Parameters
    ----------
    texts : dict of str to str
        What the settings files hold, by path.

    Returns
    -------
    dict of str to str
        What each model says, without comments, by its name.
    """
    models = {}
    for path in sorted(texts):
        if path.endswith(".prisma"):
            text = re.sub(r"//.*", "", texts[path].replace("\r\n", "\n"))
            for name, body in MODEL.findall(text):
                models.setdefault(name, body)
    return models


def read_enums(texts):
    """
    Find the enums in the Prisma schemas of a repo.

    Parameters
    ----------
    texts : dict of str to str
        What the settings files hold, by path.

    Returns
    -------
    dict of str to list of str
        The names that each allows, by its own name.
    """
    enums = {}
    for path in sorted(texts):
        if path.endswith(".prisma"):
            text = re.sub(r"//.*", "", texts[path].replace("\r\n", "\n"))
            for name, body in ENUM.findall(text):
                enums.setdefault(name, re.findall(r"^\s*(\w+)", body, re.M))
    return enums


def stored_name(name, body):
    """
    Find what a table is called in the database.

    Parameters
    ----------
    name : str
        The model.
    body : str
        What it says.

    Returns
    -------
    str
        The name in ``@@map``, or the model's own.
    """
    groups = [GROUP.match(line) for line in body.splitlines()]
    return next((group[3] for group in groups if group and group[1] == "map" and group[3]), name)


def _table(name, body, models):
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

    Returns
    -------
    Table
        The table.
    """
    stored, columns, indexes, refers = name, [], [], []
    for line in body.splitlines():
        if group := GROUP.match(line):
            if group[1] == "map":
                stored = group[3] or stored
            elif group[2] is not None:
                said = re.sub(r"\([^)]*\)", "", group[2])
                indexes.append(f"{INDEXES[group[1]]} ({', '.join(part.strip() for part in said.split(','))})")
            continue
        field = FIELD.match(line)
        if not field:
            continue
        column, kind, many, about = field.groups()
        if kind in models:
            refers += [kind] if LINKED.search(about) else []
            continue
        column = said[1] if (said := SAID.search(about)) else column
        columns.append(f"{column} {kind}{'[]' if many == '[]' else ''}{' or null' if many == '?' else ''}")
        for word in ("id", "unique"):
            if re.search(rf"(?<!@)@{word}\b", about):
                indexes.append(f"{INDEXES[word]} ({column})")
    return Table(name, stored, tuple(columns), tuple(indexes), tuple(dict.fromkeys(refers)))
