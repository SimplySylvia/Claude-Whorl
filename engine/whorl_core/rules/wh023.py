"""WH023: code that asks again and again, and starts the next question before the last answer, or never gives up."""

import re

from ..facts.seen import Clue
from ..facts.syntax import text, unwrapped
from ..facts.variables import FUNCTIONS, function_of, within
from ..layout.loop import draw_loop
from .boxes import box_at, call_box, function_picture
from .clues import clues
from .effects import own_parts
from .limits import find, is_capped, tests_of
from .retries import lets_time_pass
from .rule import Hit, Rule
from .slow import chain

SLOW = 30_000
"""Milliseconds between two turns from which an answer is almost surely back in time."""

SUM = re.compile(r"^[\d_.*\s()+]+$")
"""A time written as a number, or as a sum such as ``60 * 1000``."""

ONE_AT_A_TIME = re.compile(r"\.abort\(\)|in_?flight|lock|queue|claim", re.I)
"""Words in code that already sees to it that two turns do no harm."""


def _look(seen):
    """
    Find timers that don't wait for the last turn, and loops that wait for something for ever.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        For a timer, whether its time is known, with the lines of the timer and of what it runs. For a loop, nothing but
        its line.
    """
    named = None
    for function, _ in seen.functions:
        for _, call in seen.calls.get(function, ()):
            given = call.child_by_field_name("arguments")
            if given is None or not given.named_children or chain(call) not in (["setInterval"], ["window", "setInterval"]):
                continue
            named = _by_name(seen.functions) if named is None else named
            handed = unwrapped(given.named_children[0])
            run = _awaits(handed, named)
            every = _time(given.named_children[1], seen.root) if len(given.named_children) > 1 else None
            if run is None or (every is not None and every >= SLOW) or _is_guarded(text(handed) + text(run)):
                continue
            lines = [call.start_point.row + 1, run.start_point.row + 1]
            yield Clue(function, None, {"what": "timer", "every": every}, lines)
    for function, number, loop in seen.loops:
        counts = loop.type == "for_in_statement" or loop.child_by_field_name("increment") is not None
        if counts or is_capped(loop, seen.variables):
            continue
        waits = [call for _, call in seen.calls.get(function, ()) if within(call, loop) and lets_time_pass(call)]
        if waits and not _may_be_stopped(loop, seen.variables):
            yield Clue(function, number, {"what": "loop"}, [loop.start_point.row + 1, waits[0].start_point.row + 1])


def _by_name(functions):
    """
    Find the functions of a file by their short names.

    Parameters
    ----------
    functions : list of tuple of (str, tree_sitter.Node)
        As `facts.seen.Seen` has them.

    Returns
    -------
    dict of str to list of tree_sitter.Node
        The functions by their name, also for ``const poll = useCallback(async () => …)``.
    """
    named = {}
    for _, function in functions:
        node = function
        while node.type in {*FUNCTIONS, "arguments", "call_expression"} and node.child_by_field_name("name") is None:
            node = node.parent
        name = node.child_by_field_name("name") if node.type in {*FUNCTIONS, "variable_declarator"} else None
        if name is not None:
            named.setdefault(text(name), []).append(function)
    return named


def _awaits(handed, named):
    """
    Find the function that a timer runs and that waits for an answer.

    Parameters
    ----------
    handed : tree_sitter.Node
        What the timer is given.
    named : dict of str to list of tree_sitter.Node
        The functions of the file, by name.

    Returns
    -------
    tree_sitter.Node or None
        It, or the first one that it calls. None when nothing in the file waits.
    """
    run = handed if handed.type in FUNCTIONS else _nearest(text(handed).split(".")[-1], named, handed)
    if run is None:
        return None
    called = [_nearest(chain(call)[-1], named, handed) for call in own_parts(run, {"call_expression"})]
    return next((node for node in (run, *called) if node is not None and own_parts(node, {"await_expression"})), None)


def _nearest(name, named, place):
    """
    Choose between functions of the same name.

    Parameters
    ----------
    name : str
        The name.
    named : dict of str to list of tree_sitter.Node
        The functions of the file, by name.
    place : tree_sitter.Node
        Where the name is used.

    Returns
    -------
    tree_sitter.Node or None
        The last one before that place, or else the first.
    """
    found = named.get(name, [])
    before = [node for node in found if node.start_byte < place.start_byte]
    return before[-1] if before else next(iter(found), None)


def _time(node, root):
    """
    Work out how long a timer waits.

    Parameters
    ----------
    node : tree_sitter.Node
        The time that it is given.
    root : tree_sitter.Node
        The top of the file, where a name for it may be.

    Returns
    -------
    int or None
        In milliseconds. None when it isn't written in the file.
    """
    code = text(node)
    if node.type == "identifier":
        found = re.search(rf"\bconst {re.escape(code)}(?:: number)? = ([\d_.*\s()+]+)", text(root))
        code = found[1] if found else code
    if not SUM.match(code) or not (parts := re.findall(r"[\d_.]+", code)) or "+" in code:
        return None
    every = 1
    for part in parts:
        every *= float(part.replace("_", ""))
    return int(every)


def _is_guarded(code):
    """
    Tell whether a turn looks if the last one is still busy, or stops that one.

    Parameters
    ----------
    code : str
        The code that a timer runs.

    Returns
    -------
    bool
        True for ``if (busy) return; busy = true``.
    """
    flags = re.findall(r"^\s*([\w.]+)\s*=\s*(?!false|null|undefined|=)\S", code, re.M)
    flags += re.findall(r"([\w.]+)\.add\(", code)
    looks = [rf"if\s*\([^{{]*(?<![\w.]){re.escape(flag)}\b" for flag in flags]
    return ONE_AT_A_TIME.search(code) is not None or any(re.search(look, code) for look in looks)


def _may_be_stopped(loop, variables):
    """
    Tell whether other code can end a loop.

    Parameters
    ----------
    loop : tree_sitter.Node
        The loop.
    variables : variables.Variables
        The variables of the file.

    Returns
    -------
    bool
        Whether what decides if it goes on reads something that isn't made or changed in the loop.
    """
    for test in tests_of(loop):
        if find(test, {"this"}):
            return True
        for name in find(test, {"identifier"}):
            places, home = variables.written(name), function_of(loop)
            here = any(within(place, loop) for place in places) and all(function_of(place) == home for place in places)
            called = name.parent.type == "call_expression" and name.parent.child_by_field_name("function") == name
            if not called and not here and not variables.made_within(name, loop):
                return True
    return False


def _hits(db):
    """
    Show each timer and each loop.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each. It is less sure about a timer when its time isn't written in the file.
    """
    for clue in clues(db, "WH023"):
        first, second = clue.lines
        if clue.data["what"] == "timer":
            picture = function_picture(db, clue.node)
            box, every = call_box(picture, first)["id"], clue.data["every"]
            path = [(box, "the time is up"), (box, f"asks, and waits for the answer (L{second})")]
            path.append((box, "the time is up again, whether or not the answer is back"))
            marks = [{"line": first, "kind": "cause", "step": 3, "note": "doesn't wait for the last turn"}]
            marks.append({"line": second, "kind": "effect", "step": 2, "note": "may run twice at once"})
            why = [f"What the timer on L{first} runs waits for an answer, and the timer doesn't wait for it."]
            why.append("Nothing in it looks whether the last turn is done.")
            why.append("Its time isn't written in the file." if every is None else f"It runs every {every} ms.")
            yield Hit(picture, path, why, marks, "low" if every is None else "high")
        else:
            picture = draw_loop(db, clue.loop)
            head = picture["nodes"][1]["id"]
            path = [(head, "looks"), (box_at(picture, second)["id"], "waits a while")]
            path.append((head, "looks again, for ever if it must"))
            marks = [{"line": first, "kind": "cause", "step": 3, "note": "never gives up"}]
            marks.append({"line": second, "kind": "effect", "step": 2, "note": "waits once more"})
            why = [f"Nothing that ends the loop on L{first} counts, looks at the clock or can be set from outside."]
            yield Hit(picture, path, why, marks)


RULE = Rule(
    "WH023",
    "Polling that can overlap or never end",
    "med",
    (
        "The answer may always be back long before the next turn.",
        "What it waits for may be sure to happen, or the program may be ended from outside.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
