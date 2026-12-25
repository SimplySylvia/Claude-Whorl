"""WH034: a status that its type doesn't have, or a status that is spelled in two ways."""

import re

from ..facts.seen import Clue
from ..facts.syntax import text, unwrapped
from ..facts.variables import FUNCTIONS
from .boxes import call_box, function_picture
from .clues import clues
from .rule import Hit, Rule
from .states import declared, named, parts, shapes

COMPARES = {"===", "!==", "==", "!="}
"""Ways to look at a value."""

TYPES = {"type_alias_declaration", "interface_declaration", "class_declaration", "enum_declaration"}
"""Code that gives a type a name."""

TEXT = ["string"]
"""What `states.parts` gives for a value that can be any text."""


def _look(seen):
    """
    Find the types of a file, and each text that is compared with a value of a known type or given to one.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each type: the names it gives, or None when it gives something else. One for each type with fields. And one for
        each use of a text: the type of the value, the field of it, the value, the text, and whether the code gives it.
    """
    gives = {name: (names, line) for name, names, line in declared(seen.root)}
    for node in seen.root.named_children:
        node = node.child_by_field_name("declaration") if node.type == "export_statement" else node
        if node is not None and node.type in TYPES:
            gives.setdefault(text(node.child_by_field_name("name")), (None, node.start_point.row + 1))
    for name, (names, line) in gives.items():
        yield Clue("<file>", None, {"type": name, "gives": names}, [line])
    for name, fields in shapes(seen.root):
        yield Clue("<file>", None, {"shape": name, "fields": fields})
    for function, node in seen.functions:
        for value, given, sets in _uses(node):
            state, value = named(given), unwrapped(value)
            if state is None or not state.startswith('"'):
                continue
            kind, field = _kind(value, seen.variables)
            if kind:
                data = {"of": kind, "field": field, "on": text(value), "state": state, "sets": sets}
                yield Clue(function, None, data, [given.start_point.row + 1])


def _uses(function):
    """
    Find what a function compares a value with, or gives to it.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.

    Yields
    ------
    tuple of (tree_sitter.Node, tree_sitter.Node, bool)
        The value, what it is compared with or given, and whether the code gives it.
    """
    waiting = [function]
    while waiting:
        node = waiting.pop()
        if node.type == "binary_expression" and text(node.child_by_field_name("operator")) in COMPARES:
            yield node.child_by_field_name("left"), node.child_by_field_name("right"), False
        elif node.type == "assignment_expression":
            yield node.child_by_field_name("left"), node.child_by_field_name("right"), True
        elif node.type == "switch_case":
            yield node.parent.parent.child_by_field_name("value"), node.child_by_field_name("value"), False
        if node == function or node.type not in FUNCTIONS:
            waiting.extend(reversed(node.named_children))


def _kind(value, variables):
    """
    Find what the code says about the type of a value.

    Parameters
    ----------
    value : tree_sitter.Node
        A name, or one with a field, such as ``order.status``.
    variables : facts.variables.Variables
        The variables of the file.

    Returns
    -------
    list of str or None
        The type, as `states.parts` gives it. None when the code doesn't say, or the value is something else.
    str or None
        The field of that type.
    """
    owner = value.child_by_field_name("object") if value.type == "member_expression" else value
    if owner.type != "identifier":
        return None, None
    kind, field = variables.stated(owner)
    if kind is None or (field and owner != value):
        return None, None
    return parts(kind), field if owner == value else text(value.child_by_field_name("property"))


def _hits(db):
    """
    Show each text that a value can't be, or that is spelled in another way elsewhere.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each text in a function.
    """
    seen, types, shaped, spelled = clues(db, "WH034"), {}, {}, {}
    for clue in seen:
        if "type" in clue.data:
            types.setdefault(clue.data["type"], []).append((clue.file, clue.data["gives"], clue.lines[0]))
        elif "shape" in clue.data:
            shaped.setdefault(clue.data["shape"], []).append((clue.file, clue.data["fields"]))
    done = set()
    for clue in seen:
        if "of" not in clue.data:
            continue
        of, field, state = clue.data["of"], clue.data["field"], clue.data["state"]
        if field:
            places = _nearest(shaped.get(of[0], ()), clue.file) if len(of) == 1 else ()
            fields = places[0][1] if len(places) == 1 else {}
            owner, of = f"{of[0]}.{field}", fields.get(field)
            if of == TEXT:
                spelled.setdefault(owner, {}).setdefault(_letters(state), {}).setdefault(state, []).append(clue)
        found = of and _names(of, clue.file, types)
        if found and state not in found[0] and (clue.node, clue.data["on"], state) not in done:
            done.add((clue.node, clue.data["on"], state))
            yield _unknown(db, clue, *found)
    for owner, words in spelled.items():
        for states in words.values():
            if all(clue.data["sets"] for uses in states.values() for clue in uses):  # A message, which nothing looks at
                continue
            yield from _twice(db, owner, states)


def _nearest(places, file):
    """
    Choose the places that a name in a file stands for.

    Parameters
    ----------
    places : sequence of tuple
        All places with the name. Each starts with its file.
    file : str
        The file that uses it.

    Returns
    -------
    sequence of tuple
        The ones in the file itself, or all when it has none.
    """
    return [place for place in places if place[0] == file] or places


def _names(of, file, types):
    """
    List the names that a value can have.

    Parameters
    ----------
    of : list of str
        Its type, as `states.parts` gives it.
    file : str
        The file that uses it.
    types : dict of str to list of tuple of (str, list of str or str or None, int)
        The file, the names and the line of each type, by its name.

    Returns
    -------
    tuple of (list of str, str) or None
        The names, and where they are written. None when that isn't sure, as when two types have the same name.
    """
    names, places = [], []
    for part in of:
        if part.startswith('"'):
            names.append(part)
            continue
        found = _nearest(types.get(part, ()), file)
        gives = found[0][1] if len(found) == 1 else None
        if isinstance(gives, str):  # type Status = (typeof STATUSES)[number]
            constants = _nearest(types.get(gives, ()), found[0][0])
            gives = constants[0][1] if len(constants) == 1 else None
        if not isinstance(gives, list) or not gives[0].startswith('"'):
            return None
        names += gives
        places.append(f"{part}, {found[0][0]}:{found[0][2]}")
    return names, "; ".join(places) or "written in place"


def _unknown(db, clue, names, place):
    """
    Show a text that a value can't be.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    clue : clues.Kept
        Where it is used.
    names : list of str
        What the value can be.
    place : str
        Where that is written.

    Returns
    -------
    rule.Hit
        The finding.
    """
    on, state, line = clue.data["on"], clue.data["state"], clue.lines[0]
    shown = ", ".join(names[:6]) + (f" and {len(names) - 6} more" if len(names) > 6 else "")
    why = [f"{on} can be {shown} ({place}). {state} isn't one of them."]
    like = next((name for name in names if _is_like(name, state)), None)
    if like:
        why.append(f"{like} is, and looks much like it.")
    what = f"{on} becomes {state}, which its type doesn't have" if clue.data["sets"] else f"{on} is never {state}"
    picture = function_picture(db, clue.node)
    marks = [{"line": line, "kind": "cause", "step": 1, "note": f"{state} isn't in the type"}]
    return Hit(picture, [(call_box(picture, line)["id"], f"{what} (L{line})")], why, marks)


def _twice(db, owner, states):
    """
    Show a text that is spelled in two ways for the same field.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    owner : str
        The type and the field.
    states : dict of str to list of clues.Kept
        Where each spelling is used.

    Yields
    ------
    rule.Hit
        One for each function with a spelling that is used less than the first. None for a function that knows both.
    """
    first, *others = sorted(states, key=lambda state: -len(states[state]))
    usual = {clue.node for clue in states[first]}
    place = f"{states[first][0].file}:{states[first][0].lines[0]}"
    for state in others:
        for node, clue in {clue.node: clue for clue in reversed(states[state])}.items():
            if node in usual:
                continue
            on, line = clue.data["on"], clue.lines[0]
            why = [
                f"{owner} can be any text, so nothing checks how a status is spelled.",
                f"L{line} has {state}. {place} has {first}, for the same field.",
            ]
            what = f"{on} becomes {state}" if clue.data["sets"] else f"{on} is compared with {state}"
            marks = [{"line": line, "kind": "cause", "step": 1, "note": f"spelled {first} elsewhere"}]
            picture = function_picture(db, node)
            yield Hit(picture, [(call_box(picture, line)["id"], f"{what}, and with {first} elsewhere (L{line})")], why, marks)


def _letters(state):
    """
    Reduce a text to what stays the same when it is spelled in another way.

    Parameters
    ----------
    state : str
        The text.

    Returns
    -------
    str
        Its letters and digits, small, and each double letter once: ``Cancelled`` and ``canceled`` give the same.
    """
    return re.sub(r"([a-z])\1", r"\1", re.sub(r"[^a-z0-9]", "", state.lower())) or state


def _is_like(one, other):
    """
    Tell whether two texts differ in one or two letters.

    Parameters
    ----------
    one, other : str
        The texts, in quotes.

    Returns
    -------
    bool
        Whether they do, and are long enough for that to say something.
    """
    if min(len(one), len(other)) < 7 or abs(len(one) - len(other)) > 2:
        return _letters(one) == _letters(other)
    before = list(range(len(other) + 1))
    for row, letter in enumerate(one, 1):
        now = [row]
        for column, beside in enumerate(other, 1):
            now.append(min(before[column] + 1, now[-1] + 1, before[column - 1] + (letter != beside)))
        before = now
    return before[-1] <= 2


RULE = Rule(
    "WH034",
    "Status that its type doesn't have",
    "high",
    (
        "Finds the type by its name. Another one with the same name may be meant.",
        "The value may come from outside, with names the type leaves out.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
