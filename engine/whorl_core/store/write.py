"""Write what one file adds to the map, and take it out again."""

import json

from ..join.calls import TOP
from ..join.loops import is_async, kind_of
from .ids import circle_id, loop_ids, node_id

RUN_AT_ONCE = {"<map>", "<forEach>", "<filter>", "<reduce>", "<some>", "<every>", "<find>", "<flatMap>", "<Promise>"}
"""Functions that run as soon as they are handed over, so calling the function around them calls them too."""


def remove_file(db, path):
    """
    Take a file out of the map.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    path : str
        The file.
    """
    db.execute("DELETE FROM calls WHERE caller IN (SELECT id FROM nodes WHERE file = ?)", (path,))
    db.execute("DELETE FROM loops WHERE node IN (SELECT id FROM nodes WHERE file = ?)", (path,))
    db.execute("DELETE FROM clues WHERE node IN (SELECT id FROM nodes WHERE file = ?)", (path,))
    db.execute("DELETE FROM drawings WHERE node IN (SELECT id FROM nodes WHERE file = ?)", (path,))
    db.execute("DELETE FROM nodes WHERE file = ?", (path,))
    db.execute("DELETE FROM files WHERE path = ?", (path,))
    db.execute("DELETE FROM notes WHERE file = ?", (path,))
    db.execute("DELETE FROM depends WHERE file = ?", (path,))
    db.execute("DELETE FROM needs WHERE file = ?", (path,))
    db.execute("DELETE FROM settings WHERE path = ?", (path,))


def add_file(db, path, facts, leads, clue_leads):
    """
    Put a file's functions, calls, loops, notes and clues in the map.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    path : str
        The file.
    facts : dict
        Its facts.
    leads : dict of str to list of join.calls.Lead
        Where each call leads.
    clue_leads : list of list of join.calls.Lead
        Where each clue's names lead.
    """
    nodes, calls, loops = [], [], []
    for name, function in facts["functions"].items():
        lines, node = facts["lines"][name], node_id(path, name)
        around = _around(facts["functions"], name)
        made = (around and node_id(path, around), function["loop"], function["handed"])
        marks = (int(function["async"]), int(function["generator"]))
        nodes.append((node, "function", path, name, function["hash"], *marks, *lines["at"], *made))
        for number, (call, lead) in enumerate(zip(function["calls"], leads[name])):
            target = node_id(lead.file, lead.name) if lead.kind == "function" else None
            said = (call["to"], call["how"], int(call["await"]), call["loop"], lines["calls"][number])
            calls.append((node, number, *said, lead.kind, target, lead.file, lead.name, lead.found))
        inner = _inner_calls(facts, name) if function["loops"] else []
        for number, (loop, loop_id) in enumerate(zip(function["loops"], loop_ids(path, name, function["loops"]))):
            blocks = [{**block, "lines": at} for block, at in zip(loop["blocks"], lines["blocks"][number])]
            kind, waits = kind_of(function, number, inner), int(is_async(function, number))
            dead = [{**code, "lines": at} for code, at in zip(loop["dead"], lines["dead"][number], strict=True)]
            said = _json(dead), *lines["loops"][number], _json(blocks)
            loops.append((loop_id, kind, node, number, loop["in"], loop["kind"], waits, loop["hash"], *said, "[]"))
    notes = [(path, *at, _json(note["rules"]), note["reason"]) for note, at in zip(facts["notes"], facts["note_lines"], strict=True)]
    clues = [
        (clue["rule"], node_id(path, clue["function"]), number, clue["loop"], _json(clue["data"]), _json(at), _leads(found))
        for number, (clue, at, found) in enumerate(zip(facts["clues"], facts["clue_lines"], clue_leads, strict=True))
    ]
    db.executemany("INSERT INTO clues VALUES (?, ?, ?, ?, ?, ?, ?)", clues)
    db.executemany("INSERT INTO notes VALUES (?, ?, ?, ?, ?)", notes)
    db.executemany("INSERT INTO nodes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", nodes)
    db.executemany("INSERT INTO calls VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", calls)
    db.executemany("INSERT INTO loops VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", loops)


def add_needs(db, path, facts, needed):
    """
    Put the files that a file needs in the map.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    path : str
        The file.
    facts : dict
        Its facts.
    needed : list of tuple of (str or None, str)
        Where each of its ``needs`` leads, and its use, as `join.calls.Calls.needed` gives it.
    """
    listed = enumerate(zip(facts["need_lines"], needed, strict=True))
    rows = [(path, number, file, use, line) for number, (line, (file, use)) in listed if file and file != path]
    db.executemany("INSERT INTO needs VALUES (?, ?, ?, ?, ?)", rows)


def _leads(found):
    """
    Write where a clue's names lead.

    Parameters
    ----------
    found : list of join.calls.Lead
        One for each name.

    Returns
    -------
    str
        The JSON.
    """
    rows = [(lead.kind, node_id(lead.file, lead.name) if lead.kind == "function" else None, lead.file, lead.name) for lead in found]
    return _json(rows)


def _around(functions, name):
    """
    Find the function that another one is made in.

    Parameters
    ----------
    functions : collections.abc.Container of str
        Every function in the file.
    name : str
        The function.

    Returns
    -------
    str or None
        The name of the one around it. None for the code outside every function. That code is also what is around a function
        at the top of the file.
    """
    if name == TOP:
        return None
    while name := name.rpartition("/")[0]:
        if name in functions:
            return name
    return TOP


def _inner_calls(facts, name):
    """
    List what the functions made inside a function call.

    Parameters
    ----------
    facts : dict
        The file's facts.
    name : str
        The function.

    Returns
    -------
    list of str
        The last part of each name.
    """
    inner = [function for other, function in facts["functions"].items() if other.startswith(name + "/")]
    return [call["to"].split(".")[-1] for function in inner for call in function["calls"]]


def write_circles(db, find):
    """
    Work out the recursions again. Any change of a call can make or break one, so they are never kept.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    find : collections.abc.Callable
        `join.recursion.circles`.
    """
    before = set(db.execute("SELECT node, id FROM loops WHERE kind = 'recursion'"))
    db.execute("DELETE FROM loops WHERE kind = 'recursion'")
    calls = {}
    for caller, target in db.execute("SELECT DISTINCT caller, to_node FROM calls WHERE to_node IS NOT NULL"):
        calls.setdefault(caller, []).append(target)
    for file, name, node in db.execute("SELECT file, name, id FROM nodes WHERE name LIKE '%/<%'"):
        around, _, last = name.rpartition("/")
        if last.split("~")[0] in RUN_AT_ONCE:
            calls.setdefault(node_id(file, around), []).append(node)
    waits = {node for (node,) in db.execute("SELECT id FROM nodes WHERE async")}
    rows = []
    for circle in find(calls):
        any_waits = int(not waits.isdisjoint(circle))
        rows.append((circle_id(circle), "recursion", circle[0], None, None, None, any_waits, "", "[]", None, None, "[]", _json(circle)))
    db.executemany("INSERT INTO loops VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    changed = before ^ {(row[2], row[0]) for row in rows}
    db.executemany("DELETE FROM drawings WHERE node = ?", [(node,) for node, _ in sorted(changed)])


def _json(value):
    """
    Write a value as JSON, always in the same way.

    Parameters
    ----------
    value : list or dict
        The value.

    Returns
    -------
    str
        The JSON.
    """
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)
