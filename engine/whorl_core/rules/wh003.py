"""WH003: a loop that changes the list it goes over, so a turn is skipped or done twice."""

from ..facts.modules import names_in
from ..facts.seen import Clue
from ..facts.syntax import dotted, field, text, unwrapped
from ..facts.variables import within
from ..layout.loop import draw_loop
from .boxes import box_at
from .clues import clues
from .rule import Hit, Rule

MOVES = {"splice", "shift", "unshift", "pop", "sort", "reverse"}
"""What a list can do that takes away or moves what is still to come. ``push`` adds to the end, and is often meant."""

VIEWS = {"entries", "keys", "values"}
"""What a list can give to go over it that still reads the list itself."""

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
    gone_over, counters, by_index = _gone_over(loop)
    if gone_over is None:
        return []
    found = []
    for number, call in calls:
        called = unwrapped(call.child_by_field_name("function"))
        if called is None or called.type != "member_expression" or field(called, "property") not in MOVES:
            continue
        changed = unwrapped(called.child_by_field_name("object"))
        if not within(call, loop) or dotted(changed) != dotted(gone_over) or "?" in dotted(changed):
            continue
        if not variables.same(_root(changed), _root(gone_over)) or _ends_after(call, loop):
            continue
        written = [*variables.written(_root(changed)), *(place for counter in counters for place in variables.written(counter))]
        body = loop.child_by_field_name("body")
        if any(within(place, body) for place in written):
            continue
        sure = _sure(field(called, "property"), call.child_by_field_name("arguments"), counters, by_index)
        if sure is not None:
            found.append({"call": number, "sure": sure})
    return found


def _gone_over(loop):
    """
    Find the list that a loop goes over from the front.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    tuple of (tree_sitter.Node or None, list of tree_sitter.Node, bool)
        The list, the names each turn gives a value to, and whether it goes by a counter. No list when it goes over
        something else, such as a copy, and when a counter goes down.
    """
    nothing = None, [], False
    if loop.type == "for_in_statement":
        if not any(child.type == "of" for child in loop.children):
            return nothing
        over, left = unwrapped(loop.child_by_field_name("right")), loop.child_by_field_name("left")
        if over.type == "call_expression":  # rows.entries()
            called = unwrapped(over.child_by_field_name("function"))
            if called.type != "member_expression" or field(called, "property") not in VIEWS:
                return nothing
            over = unwrapped(called.child_by_field_name("object"))
        return (over, _names(left), False) if over.type in ("identifier", "member_expression") else nothing
    if loop.type != "for_statement":
        return nothing
    step, condition = loop.child_by_field_name("increment"), _inner(loop.child_by_field_name("condition"))
    if step is None or condition is None or condition.type != "binary_expression":
        return nothing
    counter = _counts_up(step)
    end = unwrapped(condition.child_by_field_name("right"))
    small = unwrapped(condition.child_by_field_name("left"))
    if counter is None or text(small) != text(counter) or condition.child_by_field_name("operator").type != "<":
        return nothing
    if end.type != "member_expression" or field(end, "property") != "length":
        return nothing
    return unwrapped(end.child_by_field_name("object")), [counter], True


def _counts_up(step):
    """
    Find the counter that the last part of a ``for`` moves one up.

    Parameters
    ----------
    step : tree_sitter.Node
        That part.

    Returns
    -------
    tree_sitter.Node or None
        The counter's name. None when it does anything else.
    """
    if step.type == "update_expression" and step.child_by_field_name("operator").type == "++":
        counter = step.child_by_field_name("argument")
    elif step.type == "augmented_assignment_expression" and text(step.child_by_field_name("right")) == "1":
        counter = step.child_by_field_name("left") if step.child_by_field_name("operator").type == "+=" else None
    else:
        counter = None
    return counter if counter is not None and counter.type == "identifier" else None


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


def _inner(node):
    """
    Look through the statement that the grammar puts around a ``for``'s condition.

    Parameters
    ----------
    node : tree_sitter.Node or None
        The condition.

    Returns
    -------
    tree_sitter.Node or None
        The value in it.
    """
    if node is not None and node.type == "expression_statement" and node.named_children:
        node = node.named_children[0]
    return unwrapped(node)


def _names(pattern):
    """
    Find the places in a pattern that name a variable.

    Parameters
    ----------
    pattern : tree_sitter.Node
        A name, or a pattern that takes a value apart.

    Returns
    -------
    list of tree_sitter.Node
        The places.
    """
    named, waiting, found = set(names_in(pattern)), [pattern], []
    while waiting:
        node = waiting.pop()
        if node.type in ("identifier", "shorthand_property_identifier_pattern") and text(node) in named:
            found.append(node)
        waiting.extend(node.named_children)
    return found


def _root(node):
    """
    Find the variable that a dotted name starts at.

    Parameters
    ----------
    node : tree_sitter.Node
        The name, such as ``this.rows`` or ``rows``.

    Returns
    -------
    tree_sitter.Node
        Its first part.
    """
    while node.type == "member_expression":
        node = unwrapped(node.child_by_field_name("object"))
    return node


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
        calls = [
            db.execute("SELECT name, line FROM calls WHERE caller = ? AND number = ?", (clue.node, change["call"])).fetchone()
            for change in changes
        ]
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
        The name and the line of each call that changes it.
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
    name = calls[0][0].rpartition(".")[0]
    path = [(head["id"], f"{head['label']} goes over {name}")]
    marks = [{"line": first, "kind": "effect", "step": 1, "note": f"goes over {name}"}]
    for called, line in calls:
        path.append((box_at(picture, line)["id"], f"{called}() changes it"))
        marks.append({"line": line, "kind": "cause", "step": len(path), "note": f"changes {name}"})
    marks.append({"line": first, "end_line": last, "kind": "span"})
    why = [f"{head['label']} (L{first}) reads {name} itself on every turn, not a copy of it."]
    why += [f"{called}() (L{line}) moves or takes away items, and the loop goes on after it." for called, line in calls]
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
)
"""The rule."""
