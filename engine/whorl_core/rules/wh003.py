"""WH003: a loop that changes the list it goes over, so a turn is skipped or done twice."""

import re

from ..facts.seen import Clue
from ..facts.syntax import called, dotted, field, text, unwrapped
from ..facts.variables import within
from ..layout.loop import draw_loop
from .boxes import box_at
from .clues import clues
from .lists import gone_over, root_name
from .python import changes
from .rule import Hit, Rule

MOVES = {"splice", "shift", "unshift", "pop", "sort", "reverse"}
"""What a list can do that takes away or moves what is still to come. ``push`` adds to the end, and is often meant."""

LEAVES = {"return_statement", "throw_statement"}
"""What always ends a loop that it is in."""

TAKES_BREAK = {"for_statement", "for_in_statement", "while_statement", "do_statement", "switch_statement"}
"""What a ``break`` inside it ends."""


def _look(seen):
    """
    Find loops that change the list they go over.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each, with its changes.
    """
    for function, number, loop in seen.loops:
        if found := _changes(loop, seen.calls.get(function, ()), seen.variables):
            yield Clue(function, number, {"changes": found})


def _changes(loop, calls, variables):
    """
    List the calls in a loop that change the list it goes over.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.
    calls : list of tuple of (int, tree_sitter.Node)
        The calls in the same function that may be inside it, with their numbers.
    variables : variables.Variables
        The variables of the file.

    Returns
    -------
    list of dict
        ``call``, the call's number, and ``sure``: whether it surely moves something that is still to come. A call is left out
        when the loop ends right after it, or makes up for it by moving its counter.
    """
    over, counters, by_index = gone_over(loop)
    if over is None:
        return []
    found = []
    for number, call in calls:
        what = unwrapped(called(call))
        if what is None or what.type != "member_expression" or field(what, "property") not in MOVES:
            continue
        changed = unwrapped(what.child_by_field_name("object"))
        if not within(call, loop) or dotted(changed) != dotted(over) or "?" in dotted(changed):
            continue
        if not variables.same(root_name(changed), root_name(over)) or _ends_after(call, loop):
            continue
        written = [*variables.written(root_name(changed)), *(place for counter in counters for place in variables.written(counter))]
        body = loop.child_by_field_name("body")
        if any(within(place, body) for place in written):
            continue
        sure = _sure(field(what, "property"), call.child_by_field_name("arguments"), counters, by_index)
        if sure is not None:
            found.append({"call": number, "sure": sure})
    return found


def _sure(method, arguments, names, by_index):
    """
    Judge what a change does to the turns that follow.

    Parameters
    ----------
    method : str
        What is called on the list.
    arguments : tree_sitter.Node
        What it is given.
    names : list of tree_sitter.Node
        The names each turn gives a value to.
    by_index : bool
        Whether the loop goes by a counter.

    Returns
    -------
    bool or None
        Whether it surely moves something that is still to come. None when it surely or likely doesn't.
    """
    if method != "splice":
        # A loop with a counter that takes from the end just stops sooner.
        return None if by_index and method == "pop" else True
    given = [node for node in arguments.named_children if node.type != "comment"]
    if not given:
        return None
    if len(given) > 2 and (text(given[1]) == str(len(given) - 2) or any(node.type == "spread_element" for node in given)):
        return None  # splice(i, 1, other) puts one in the place of another
    if len(given) == 2 and text(given[1]) == "0":
        return None
    at_this_one = text(unwrapped(given[0])) in [text(name) for name in names]
    if by_index:
        return True if at_this_one else None  # splice(j, 1) may take away something further on
    looked_up = any(f".{word}(" in text(given[0]) for word in ("indexOf", "findIndex"))
    return at_this_one or looked_up


def _ends_after(call, loop):
    """
    Tell whether a loop always ends once a call in it is done.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    bool
        Whether a ``break``, ``return`` or ``throw`` follows it, with nothing that can go round again in between.
    """
    node = call
    while node.id != loop.id:
        if node.type in LEAVES:
            return True
        after = node.next_named_sibling if node.parent.type in ("statement_block", "switch_case", "switch_default") else None
        while after is not None and not _may_go_round(after):
            labelled = after.type == "break_statement" and after.named_child_count > 0
            if after.type in LEAVES or labelled or (after.type == "break_statement" and _broken_by(after) == loop.id):
                return True
            after = after.next_named_sibling
        if after is not None:
            return False
        node = node.parent
    return False


def _may_go_round(node):
    """
    Tell whether a statement has a ``continue`` in it, which may start the next turn early.

    Parameters
    ----------
    node : tree_sitter.Node
        The statement.

    Returns
    -------
    bool
        Whether it does, also when the ``continue`` belongs to a loop inside it.
    """
    waiting = [node]
    while waiting:
        node = waiting.pop()
        if node.type == "continue_statement":
            return True
        waiting.extend(node.named_children)
    return False


def _broken_by(node):
    """
    Find what a ``break`` with no label ends.

    Parameters
    ----------
    node : tree_sitter.Node
        The ``break``.

    Returns
    -------
    int
        The id of the loop's or the switch's node.
    """
    while node.type not in TAKES_BREAK:
        node = node.parent
    return node.id


def _hits(db):
    """
    Find loops that take from the list they go over, or put its items in another order.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each loop, by file and line. Its path leads through every change.
    """
    for clue in clues(db, "WH003"):
        changes = clue.data["changes"]
        calls = []
        for at, change in enumerate(changes):
            if "code" in change:  # a ``del`` in Python, which calls nothing
                calls.append((change["code"], clue.lines[at]))
                continue
            row = "SELECT name, line FROM calls WHERE caller = ? AND number = ?"
            name, line = db.execute(row, (clue.node, change["call"])).fetchone()
            calls.append((f"{name}()", line))
        yield _hit(db, clue.loop, calls, "med" if any(change["sure"] for change in changes) else "low")


def _hit(db, loop, calls, confidence):
    """
    Show where a loop changes its list.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    loop : str
        Its id.
    calls : list of tuple of (str, int)
        What each change is, such as ``rows.shift()``, and its line.
    confidence : str
        How sure that is.

    Returns
    -------
    rule.Hit
        The hit.
    """
    [first, last] = db.execute("SELECT first_line, last_line FROM loops WHERE id = ?", (loop,)).fetchone()
    picture = draw_loop(db, loop)
    head = picture["nodes"][1]
    name = re.split(r"\[|\.\w+\(\)$", calls[0][0].removeprefix("del "))[0]
    path = [(head["id"], f"{head['label']} goes over {name}")]
    marks = [{"line": first, "kind": "effect", "step": 1, "note": f"goes over {name}"}]
    for called, line in calls:
        path.append((box_at(picture, line)["id"], f"{called} changes it"))
        marks.append({"line": line, "kind": "cause", "step": len(path), "note": f"changes {name}"})
    marks.append({"line": first, "end_line": last, "kind": "span"})
    why = [f"{head['label']} (L{first}) reads {name} itself on every turn, not a copy of it."]
    why += [f"{called} (L{line}) moves or takes away items, and the loop goes on after it." for called, line in calls]
    return Hit(picture, path, why, marks, confidence)


RULE = Rule(
    "WH003",
    "List changed while looping over it",
    "med",
    (
        "Taking away something the loop has already passed, or won't reach, may be meant.",
        "The name may stand for something that isn't a list and only has a method with the same name.",
    ),
    _hits,
    look=_look,
    look_python=changes.look,
)
"""The rule."""
