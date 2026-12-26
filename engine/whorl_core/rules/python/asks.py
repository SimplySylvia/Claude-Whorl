"""Find Python loops that send one query or request for each item of a list, for WH015."""

import re

from ...facts.python.syntax import dotted, names_in
from ...facts.seen import Clue
from ...facts.syntax import text
from ..slow import WRITING_SQL
from .tree import FUNCTIONS, LEAVES, LOOPS, around, given_in, inside, over

SESSION = re.compile(
    r"(^|\.)(\w*session|db|database|conn|connection|cursor|cur)\."
    r"(exec|execute|scalars?|scalar_one\w*|fetch(one|all|row|val)?)$"
)
"""What sends SQL, by the names SQLAlchemy and the drivers have for it."""

ASKS_FOR = re.compile(r"\bselect\(|\bSELECT\b")
"""What a query looks like that only gets something."""

CHANGES = re.compile(r"\b(insert|update|delete)\(|\b(INSERT INTO|UPDATE|DELETE FROM)\b")
"""What one looks like that changes something."""

ENDS = {
    "get", "first", "last", "count", "exists", "aggregate", "latest", "earliest", "one", "one_or_none", "all", "scalar", "scalar_one",
    "aget", "afirst", "alast", "acount", "aexists", "aaggregate",
}  # fmt: skip
"""What makes a query of Django or SQLAlchemy run. Before that it is only put together. For Django, ``all`` isn't one."""

WEB = re.compile(r"^(requests|httpx)\.(get|head)$|(^|\.)redis\w*\.(h?get|hgetall|exists)$")
"""Calls that ask another program for something."""

WEB_LATER = re.compile(r"(^|\.)(\w*client|http|\w*session|redis\w*)\.(get|head|hget|hgetall|fetch)$")
"""The same for those that only count with an ``await``."""

TABLE = re.compile(r"\b(\w+)\.(?:objects|c)\b|\bselect_from\((\w+)|session\.(?:query|get)\((\w+)\b(?!\.)")
"""Where a query says which model or table it asks."""

MANY_AT_ONCE = re.compile(r"__in\b|\.in_\(|\bANY\(|\bIN \(|\bin_bulk\b|\bmget\b", re.I)
"""What a query looks like that already asks for many items."""

PARTS = re.compile(r"batch|chunk|page|slice|part|range\([^()]*,[^()]*,", re.I)
"""Names of a group of items. A query for each group is what helps."""


def look(seen):
    """
    Find calls in a loop over a list that ask for something about the item.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        As those of WH015 for TypeScript.
    """
    for function, number, loop in seen.loops:
        if loop.type != "for_statement" or any(child.type == "async" for child in loop.children) or _is_short(loop):
            continue
        body = loop.child_by_field_name("body")
        if any(part.type in (*LEAVES[:1], "break_statement") for part in inside(body)):
            continue
        item, carried = _names(loop)
        for at, call in seen.calls.get(function, ()):
            if not body.start_byte <= call.start_byte < body.end_byte or around(call, (*LOOPS, *FUNCTIONS)) != loop:
                continue
            whole = _whole(call)
            what = _outside(call, whole)
            used = {text(part) for part in inside(whole) if part.type == "identifier"}
            if what == "tells" or _other_table(whole, item) or MANY_AT_ONCE.search(text(whole)) or not used & item or used & carried:
                continue
            yield Clue(function, number, {"call": at, "sure": what == "asks"}, [call.start_point.row + 1])


def _is_short(loop):
    """
    Tell whether a loop goes over a few things that are written in the code, or over groups of items.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    bool
        Whether it does: ``("day", "week")``, ``KINDS``, ``range(3)``, ``chunked(rows, 50)``, or a ``range`` with a step.
    """
    goes_over = loop.child_by_field_name("right")
    if goes_over.type in ("list", "tuple", "set") or re.match(r"range\(\d+\)$|[\w.]*\b[A-Z][A-Z0-9_]*$", over(loop)):
        return True
    return bool(PARTS.search(over(loop)) or PARTS.search(text(loop.child_by_field_name("left"))))


def _names(loop):
    """
    Sort the names that a turn gives a value to.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    item : set of str
        Those that start anew each turn: the item, and what is made from it.
    carried : set of str
        Those that also have a value before the loop, so that a turn may rest on the one before. Those questions can't be asked together.
    """
    first = set(names_in(loop.child_by_field_name("left")))
    made = {name for name, _ in given_in(loop.child_by_field_name("body"))} | first
    function = around(loop, FUNCTIONS)
    before = {name for name, at in given_in(function) if at.start_byte < loop.start_byte}
    if function.type == "function_definition":
        before |= set(names_in(function.child_by_field_name("parameters")))
    # A loop before this one may use the same names, and those start anew here too.
    first_said = {name for name in made if _starts_anew(name, loop)}
    return first | first_said | (made - before), (made & before) - first - first_said


def _starts_anew(name, loop):
    """
    Tell whether each turn gives a name its value before it is used.

    Parameters
    ----------
    name : str
        The name.
    loop : tree_sitter.Node
        The loop.

    Returns
    -------
    bool
        Whether a plain statement of the loop's body does, and nothing above it has the name.
    """
    for statement in loop.child_by_field_name("body").named_children:
        does = statement.named_children[0] if statement.type == "expression_statement" and statement.named_children else None
        if does is not None and does.type == "assignment" and name in names_in(does.child_by_field_name("left")):
            value = does.child_by_field_name("right")
            return value is not None and name not in [text(part) for part in inside(value) if part.type == "identifier"]
        if any(part.type == "identifier" and text(part) == name for part in inside(statement)):
            return False
    return False


def _whole(call):
    """
    Find the whole chain that a call starts.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    tree_sitter.Node
        ``Order.objects.filter(id=id).first()`` for the ``filter`` in it.
    """
    while (part := call.parent).type == "attribute" and part.parent.type == "call" and part.parent.child_by_field_name("function") == part:
        call = part.parent
    return call


def _outside(call, whole):
    """
    Say what a call reaches outside the program.

    Parameters
    ----------
    call, whole : tree_sitter.Node
        The call, and the chain it starts.

    Returns
    -------
    str or None
        ``asks`` when it only gets something, ``tells`` when it changes something. None when it isn't known to reach outside.
    """
    name = dotted(call.child_by_field_name("function"))
    if WEB.search(name) or (WEB_LATER.search(name) and call.parent.type == "await"):
        return "asks"
    chain = [part.rpartition(".")[2] for part in _methods(call, whole)]
    if "select_for_update" in chain or "with_for_update" in chain:  # it holds the row, one after the other is the point
        return "tells"
    if re.search(r"\.objects\.\w+$", name):
        return "asks" if set(chain) & (ENDS - {"all"}) else "tells"
    if name.endswith("session.query"):
        return "asks" if set(chain) & ENDS else "tells"
    handed = [part for part in call.child_by_field_name("arguments").named_children if part.type != "comment"]
    if name.endswith("session.get") and len(handed) > 1 and text(handed[0])[:1].isupper():
        return "asks"
    if not SESSION.search(name) or not handed:
        return None
    sent = text(handed[0])
    if handed[0].type == "identifier":
        made = [part for given, part in given_in(around(call, FUNCTIONS)) if given == sent and part.start_byte < call.start_byte]
        sent = text(made[-1]) if made else ""
    if WRITING_SQL.search(sent) or CHANGES.search(sent):
        return "tells"
    return "asks" if ASKS_FOR.search(sent) else None


def _other_table(whole, item):
    """
    Tell whether each turn asks another table, so that one query can't do for all.

    Parameters
    ----------
    whole : tree_sitter.Node
        The chain of calls.
    item : set of str
        The names that start anew each turn.

    Returns
    -------
    bool
        Whether the model or the table is one of them: ``model.objects``, ``select(table.c.id)``, ``select_from(table)``.
    """
    return any(name in item for names in TABLE.findall(text(whole)) for name in names)


def _methods(call, whole):
    """
    List what a chain calls, from its start.

    Parameters
    ----------
    call, whole : tree_sitter.Node
        Its first call, and the chain.

    Returns
    -------
    list of str
        The names, the last one first.
    """
    found = [dotted(whole.child_by_field_name("function"))]
    while whole != call:
        whole = whole.child_by_field_name("function").child_by_field_name("object")
        found.append(dotted(whole.child_by_field_name("function")))
    return found
