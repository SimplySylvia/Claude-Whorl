"""Find the function that a question is about, and say where one is."""

import re
from pathlib import Path
from typing import NamedTuple

from ..layout.words import function_label
from .tool import CantAnswer

FILE = {"type": "string", "description": "A path from the top of the repo, such as src/orders.ts."}
"""The schema of a file."""

SYMBOL = {"type": "string", "description": "A function in that file: total, or Cart.total when several have the name."}
"""The schema of a function's name."""

MOST_CHOICES = 12
"""How many functions are named when a question fits several, or none."""


class Function(NamedTuple):
    """
    A function on the map.

    Attributes
    ----------
    id : str
        Its id in the store. Its picture is ``fn-`` and this.
    file : str
        Its file.
    name : str
        Its full name: ``Cart.total`` for a method, ``total/round`` for a function made in another.
    first, last : int
        Its lines.
    """

    id: str
    file: str
    name: str
    first: int
    last: int

    def __str__(self):
        """
        Say which function it is and where.

        Returns
        -------
        str
            For example ``total() src/cart.ts:12 fn-1b2c``.
        """
        return f"{function_label(self.file, self.name)} {self.file}:{self.first} fn-{self.id}"


COLUMNS = "id, file, name, first_line, last_line"
"""What a `Function` is read from."""


def find_file(chart, file):
    """
    Find a file on the map.

    Parameters
    ----------
    chart : tool.Map
        The map.
    file : str
        Its path from the top of the repo, or its full path.

    Returns
    -------
    str
        Its path from the top.
    """
    path = Path(file)
    if path.is_absolute():
        path = path.resolve()
        if not path.is_relative_to(chart.root.resolve()):
            raise CantAnswer(f"{file} is outside this repo.")
        path = path.relative_to(chart.root.resolve())
    name = path.as_posix()
    if chart.db.execute("SELECT 1 FROM files WHERE path = ? AND kind != 'settings'", (name,)).fetchone():
        return name
    last = name.rpartition("/")[2]
    rows = chart.db.execute("SELECT path FROM files WHERE kind != 'settings' ORDER BY path")
    near = [other for (other,) in rows if other.rpartition("/")[2] == last]
    said = f" Did you mean {', '.join(near[:MOST_CHOICES])}?" if near else " Only TypeScript and Python files (.ts, .tsx, .py) that git knows are."
    raise CantAnswer(f"{name} isn't on the map.{said}")


def find_function(chart, file, symbol):
    """
    Find a function by its name.

    Parameters
    ----------
    chart : tool.Map
        The map.
    file : str
        Its file.
    symbol : str
        Its name, with or without what it is made in. ``fn-`` and an id works too.

    Returns
    -------
    Function
        The function.
    """
    if symbol.startswith("fn-"):
        return function(chart.db, symbol.removeprefix("fn-").partition("#")[0])
    file = find_file(chart, file)
    words = [word for word in re.split(r"[/.]", symbol.removesuffix("()")) if word]
    rows = chart.db.execute(f"SELECT {COLUMNS} FROM nodes WHERE file = ? AND name != '<file>' ORDER BY first_line, name", (file,))
    known = [Function(*row) for row in rows]
    fits = [one for one in known if words and _words(one.name)[-len(words) :] == words]
    exact = [one for one in fits if len(_words(one.name)) == len(words)]
    fits = exact or fits
    if len(fits) == 1:
        return fits[0]
    named = [f"{one.name.replace('/', '.')} (line {one.first})" for one in fits or known if fits or "<" not in one.name]
    listed = ", ".join(named[:MOST_CHOICES]) + (f" and {len(named) - MOST_CHOICES} more" if len(named) > MOST_CHOICES else "")
    if fits:
        raise CantAnswer(f"{len(fits)} functions in {file} fit {symbol}: {listed}. Ask with the longer name.")
    raise CantAnswer(f"There is no function {symbol} in {file}. It has {listed or 'none with a name'}.")


def _words(name):
    """
    Split a full name into its parts.

    Parameters
    ----------
    name : str
        The name, such as ``Cart.total~2``.

    Returns
    -------
    list of str
        ``Cart`` and ``total``. The number only tells two of the same name apart.
    """
    return [re.sub(r"~\d+$", "", part) for part in re.split(r"[/.]", name)]


def function(db, node):
    """
    Read one function.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        Its id.

    Returns
    -------
    Function
        The function.
    """
    row = db.execute(f"SELECT {COLUMNS} FROM nodes WHERE id = ?", (node,)).fetchone()
    if not row:
        raise CantAnswer(f"No function on the map is called fn-{node}. Its code may have been renamed or removed.")
    return Function(*row)


def not_followed(db, one):
    """
    Count the calls that may lead to a function, but that names alone can't settle.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    one : Function
        The function.

    Returns
    -------
    int
        How many calls to something of that name couldn't be followed.
    """
    last = _words(one.name)[-1]
    if last.startswith("<"):
        return 0
    names = db.execute("SELECT name, count(*) FROM calls WHERE leads = 'unresolved' AND name LIKE ? GROUP BY name", (f"%{last}",))
    return sum(count for name, count in names if re.split(r"[.?]+", name)[-1] == last)


def said_not_followed(db, one):
    """
    Say how sure it is that no caller is missing.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    one : Function
        The function.

    Returns
    -------
    list of str
        One line or none.
    """
    count = not_followed(db, one)
    if not count:
        return []
    what = "1 more call" if count == 1 else f"{count} more calls"
    return [f"Not sure: {what} to something named {_words(one.name)[-1]} couldn't be followed. Search for the name to be certain."]
