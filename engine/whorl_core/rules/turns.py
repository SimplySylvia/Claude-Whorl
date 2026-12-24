"""What the rules about loops that never end have in common."""

from ..layout.loop import draw_loop
from .rule import Hit


def stops_the_program(db, node, number):
    """
    Tell whether a loop ends the whole program.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    node : str
        The id of the function it is in.
    number : int
        Its number there.

    Returns
    -------
    bool
        Whether it, or a loop inside it, calls ``process.exit``.
    """
    inside = "WITH RECURSIVE part(n) AS (SELECT ? UNION SELECT number FROM loops, part WHERE node = ? AND inside = n)"
    exits = " SELECT 1 FROM calls WHERE caller = ? AND name = 'process.exit' AND loop IN (SELECT n FROM part)"
    return db.execute(inside + exits, (number, node, node)).fetchone() is not None


def every_turn(db, loop, problem, why):
    """
    Show how every turn of a loop leads to the next.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    loop : str
        Its id.
    problem : str
        What is wrong at its head, in a few words.
    why : list of str
        The facts that matched. ``{head}`` stands for the head and its line.

    Returns
    -------
    Hit
        The hit.
    """
    [first, last] = db.execute("SELECT first_line, last_line FROM loops WHERE id = ?", (loop,)).fetchone()
    picture = draw_loop(db, loop)
    boxes = {box["id"]: box for box in picture["nodes"]}
    head = picture["nodes"][1]
    path = [(head["id"], f"{head['label']}: {problem}")]
    marks = [{"line": first, "kind": "cause", "step": 1, "note": problem}]
    ways = [wire["from"] for wire in picture["edges"] if wire["to"] == head["id"] and wire["kind"] in ("back", "continue")]
    for box in dict.fromkeys(ways):
        if box != head["id"]:
            path.append((box, f"{boxes[box]['label']} leads back to the start"))
            marks.append({"line": boxes[box]["lines"][-1], "kind": "effect", "step": len(path), "note": f"back to L{first}"})
    marks.append({"line": first, "end_line": last, "kind": "span"})
    return Hit(loop, picture, path, [line.replace("{head}", f"{head['label']} (L{first})") for line in why], marks)
