"""WH027: a request that sets the status of a row, whatever the status is now."""

import re

from ..entries.find import entries
from ..facts.seen import Clue
from ..facts.syntax import given, text, unquoted, unwrapped
from ..facts.variables import FUNCTIONS
from ..layout.contents import owners
from .boxes import call_box, function_picture
from .clues import clues
from .rule import Hit, Rule
from .slow import chain
from .states import named

STATUS = re.compile(r"\w*(?:status|state|stage|phase)", re.I)
"""Fields that say how far something is."""

SETS = ("update", "updateMany", "updateManyAndReturn")
"""The methods of a Prisma model that change rows that are there."""

SQL = re.compile(r"[\"'`(]\s*update\s+[\"\w.]*?\"?(\w+)\"?\s+(?:as\s+\w+\s+)?set\s+(.*?)\swhere\s(.*)", re.I | re.S)
"""SQL that changes rows: the table, what it sets, and which rows."""

SQL_SETS = re.compile(rf"\"?\b({STATUS.pattern})\"?\s*=\s*('[\w-]+')", re.I)
"""A status that SQL sets to a fixed name."""

FIXED = re.compile(r"[\"A-Z]")
"""How a name starts that is always the same. ``input.status`` can be any."""

HIGHEST = 3
"""How many callers up from the change the search for a check goes."""

READS = {"member_expression": "property", "pair": "key", "pair_pattern": "key"}
"""Code that names a field, and the part of it that is the name."""


def _look(seen):
    """
    Find the changes of a status, and where each function looks at one.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each change: the table, the field, the name it gets, and whether it is only made for some statuses. One for each
        function that names such a field in any other place: the fields, with the line of the first time each. And one for each
        function with branches of which only one runs: the first and the last line of each.
    """
    changes = []
    for function, calls in seen.calls.items():
        for at, call in calls:
            for table, field, state, asks in _changes(call):
                changes.append((call.start_byte, call.end_byte))
                yield Clue(function, None, {"sets": field, "of": table, "to": state, "asks": asks, "call": at}, [call.start_point.row + 1])
    for function, node in seen.functions:
        looks, branches = {}, list(_branches(node))
        for name, place in _named_fields(node):
            if not any(start <= place.start_byte < end for start, end in changes):
                looks.setdefault(name.lower(), place.start_point.row + 1)
        if looks:
            yield Clue(function, None, {"looks": list(looks)}, list(looks.values()))
        if branches:
            yield Clue(function, None, {"branches": len(branches) // 2}, branches)


def _inside(function):
    """
    Go through the code of a function, without the functions inside it, which have clues of their own.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.

    Yields
    ------
    tree_sitter.Node
        Each piece of code, in order.
    """
    waiting = [function]
    while waiting:
        node = waiting.pop()
        yield node
        if node == function or node.type not in FUNCTIONS:
            waiting.extend(reversed(node.named_children))


def _branches(function):
    """
    Find the branches of which only one runs.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.

    Yields
    ------
    int
        The first line of a branch, then its last line, then those of the next.
    """
    for node in _inside(function):
        parts = [node] if node.type in ("switch_case", "switch_default") else []
        if node.type == "if_statement" and (other := node.child_by_field_name("alternative")):
            parts = [node.child_by_field_name("consequence"), other]
        for part in parts:
            yield part.start_point.row + 1
            yield part.end_point.row + 1


def _named_fields(function):
    """
    Find the places where a function names a status.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.

    Yields
    ------
    tuple of (str, tree_sitter.Node)
        The name and where it is, in the order of the code.
    """
    for node in _inside(function):
        part = node.child_by_field_name(READS[node.type]) if node.type in READS else node
        if part is not None and (node.type in READS or node.type.startswith("shorthand_property_identifier")):
            name = _name(part)
            if STATUS.fullmatch(name) and not _is_web(node):
                yield name, part
        elif node.type in ("string", "template_string"):
            for name in set(STATUS.findall(text(node))):
                yield name, node


def _is_web(node):
    """
    Tell whether a status is that of a web reply, such as ``{ status: 404 }`` or ``res.status(404)``.

    Parameters
    ----------
    node : tree_sitter.Node
        The code that names it.

    Returns
    -------
    bool
        Whether it is.
    """
    if node.type == "pair":
        return unwrapped(node.child_by_field_name("value")).type == "number"
    around = node.parent
    if around.type == "object_assignment_pattern":  # ``{ status = 200 }``
        return around.child_by_field_name("right").type == "number"
    if node.type == "shorthand_property_identifier":  # ``new Response(body, { status })``
        return around.parent.type == "arguments" and around.parent.parent.type == "new_expression"
    return node.type == "member_expression" and around.type == "call_expression" and around.child_by_field_name("function") == node


def _name(key):
    """
    Read the name of a field.

    Parameters
    ----------
    key : tree_sitter.Node
        The name as it is written, which may be in quotes.

    Returns
    -------
    str
        The name.
    """
    return unquoted(key) if key.type == "string" else text(key)


def _changes(call):
    """
    Read what a call does to a status.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Yields
    ------
    tuple of (str, str, str, bool)
        The table, the field, the fixed name that it gets, and whether the call may ask for the status that it has before.
    """
    names, handed = chain(call), given(call)
    if not handed:
        return
    first = unwrapped(handed[0])
    if len(names) > 1 and names[-1] in SETS and first.type == "object":
        parts = _fields(first)
        where, data = parts.get("where"), parts.get("data")
        if where is None or data is None or data.type != "object":
            return
        for field, value in _fields(data).items():
            if STATUS.fullmatch(field) and (state := named(value)) and FIXED.match(state):
                yield names[-2], field, state, where.type != "object" or _asks(where, field)
    elif first.type in ("string", "template_string") and (sql := SQL.match(text(first))):
        for field, state in SQL_SETS.findall(sql[2]):
            yield sql[1], field, state, bool(re.search(rf"\b{field}\b|\b(and|or|where)\s*\$\{{", f"where {sql[3]}", re.I))


def _asks(where, field):
    """
    Tell whether a condition may be about a field.

    Parameters
    ----------
    where : tree_sitter.Node
        The condition, as an object.
    field : str
        The field.

    Returns
    -------
    bool
        True also when a part of it comes from somewhere else.
    """
    return any(part.type == "spread_element" for part in where.named_children) or bool(re.search(rf"\b{field}\b", text(where)))


def _fields(made):
    """
    Read an object.

    Parameters
    ----------
    made : tree_sitter.Node
        The object.

    Returns
    -------
    dict of str to tree_sitter.Node
        What each name stands for.
    """
    found = {}
    for part in made.named_children:
        if part.type == "pair":
            key = part.child_by_field_name("key")
            found[_name(key)] = unwrapped(part.child_by_field_name("value"))
        elif part.type == "shorthand_property_identifier":
            found[text(part)] = part
    return found


class _Ways:
    """
    Finds how a request gets to a change without a look at the status.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    seen : list of clues.Kept
        What `_look` noted.
    """

    def __init__(self, db, seen):
        self.owner, self.looks, self.callers, self.calls = owners(db), {}, {}, {}
        self.branches = {}
        for clue in seen:
            if "branches" in clue.data:
                self.branches.setdefault(self.owner[clue.node], []).extend(zip(clue.lines[::2], clue.lines[1::2], strict=True))
            for field, line in zip(clue.data.get("looks", ()), clue.lines, strict=False):
                self.looks.setdefault((self.owner[clue.node], field), []).append(line)
        for caller, target, line in db.execute("SELECT caller, to_node, line FROM calls WHERE to_node IS NOT NULL ORDER BY caller, number"):
            self.callers.setdefault(self.owner[target], []).append((self.owner[caller], line))
            self.calls.setdefault(self.owner[caller], []).append((self.owner[target], line))
        for node, around, line in db.execute("SELECT id, around, first_line FROM nodes WHERE around IS NOT NULL ORDER BY id"):
            if self.owner[node] == node:
                self.callers.setdefault(node, []).append((self.owner[around], line))
        self.starts = {self.owner[node]: f"{one.method} {one.path}" for one in entries(db) if one.kind == "route" for node in one.runs}
        handed = "SELECT n.id FROM nodes n JOIN calls c ON c.caller = n.around AND c.number = n.handed WHERE c.name LIKE '%.mutation'"
        self.starts |= {self.owner[node]: "A tRPC mutation" for node, in db.execute(handed)}

    def find(self, node, field, line):
        """
        Find the shortest way.

        Parameters
        ----------
        node : str
            The function that changes the status.
        field : str
            The status.
        line : int
            The line of the change.

        Returns
        -------
        str or None
            The request at its start. None when something on every way looks at the status first.
        """
        waiting, been = [(self.owner[node], line, 0)], set()
        while waiting:
            here, until, up = waiting.pop(0)
            if here in been or self._is_checked(here, field.lower(), until):
                continue
            been.add(here)
            if here in self.starts:
                return self.starts[here]
            if up < HIGHEST:
                waiting += [(caller, at, up + 1) for caller, at in self.callers.get(here, ())]
        return None

    def _is_checked(self, function, field, until):
        """
        Tell whether a function looks at a status before a line, by itself or in something that it calls.

        A function that it calls in another branch, such as another case of the same ``switch``, doesn't count.

        Parameters
        ----------
        function : str
            The function.
        field : str
            The status, in lower case.
        until : int
            The line.

        Returns
        -------
        bool
            Whether it does.
        """
        if any(line <= until for line in self.looks.get((function, field), ())):
            return True
        others = [(start, end) for start, end in self.branches.get(function, ()) if not start <= until <= end]
        before = [line for target, line in self.calls.get(function, ()) if line < until and (target, field) in self.looks]
        return any(not any(start <= line <= end for start, end in others) for line in before)


def _hits(db):
    """
    Show the changes that no look at the status comes before.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each change.
    """
    seen = clues(db, "WH027")
    changes, given_names = [clue for clue in seen if "sets" in clue.data], {}
    for clue in changes:
        given_names.setdefault((clue.data["of"], clue.data["sets"]), set()).add(clue.data["to"])
    ways = None
    for clue in changes:
        table, field, state = clue.data["of"], clue.data["sets"], clue.data["to"]
        others = sorted(given_names[table, field] - {state})
        if clue.data["asks"] or not others:
            continue
        ways = ways or _Ways(db, seen)
        line = clue.lines[0]
        start = ways.find(clue.node, field, line)
        if not start:
            continue
        picture = function_picture(db, clue.node)
        why = [
            f"{start} leads to this change, and it sets {field} of {table} to {state} for any {field} it has.",
            f"Elsewhere the code sets it to {', '.join(others[:4])}{' and more' if len(others) > 4 else ''}, and this overwrites that.",
            f"Neither the condition of the change nor the code before it looks at {field}.",
        ]
        marks = [{"line": line, "kind": "cause", "step": 1, "note": f"sets {field} without asking what it was"}]
        yield Hit(picture, [(call_box(picture, line)["id"], f"{field} of {table} becomes {state} (L{line})")], why, marks)


RULE = Rule(
    "WH027",
    "Status changed without a look at the one before",
    "med",
    (
        "The database may refuse the change, with a trigger or a constraint.",
        "Every status may lead to this one, such as when somebody can cancel at any time.",
        "A check may be further away than Whorl looks, or go by another name.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
