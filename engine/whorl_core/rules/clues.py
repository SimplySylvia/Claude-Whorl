"""Get back what a rule saw while the code was read."""

import json
from typing import NamedTuple


class Kept(NamedTuple):
    """
    A clue, with where it is on the map.

    Attributes
    ----------
    node : str
        The id of the function it is in.
    loop : str or None
        The id of the loop it is about.
    number : int or None
        The loop's number in its function.
    data : dict
        What the rule saw.
    lines : list of int
        The lines it is about.
    file : str
        The file.
    """

    node: str
    loop: str | None
    number: int | None
    data: dict
    lines: list
    file: str


def clues(db, rule):
    """
    List what a rule saw.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    rule : str
        The rule's id.

    Returns
    -------
    list of Kept
        In the order of the code, file by file.
    """
    rows = db.execute(
        "SELECT c.node, l.id, c.loop, c.data, c.lines, n.file FROM clues c JOIN nodes n ON n.id = c.node"
        " LEFT JOIN loops l ON l.node = c.node AND l.number = c.loop WHERE c.rule = ?"
        " ORDER BY n.file, coalesce(l.first_line, n.first_line), c.node, c.number",
        (rule,),
    ).fetchall()
    return [Kept(node, loop, number, json.loads(data), json.loads(lines), file) for node, loop, number, data, lines, file in rows]
