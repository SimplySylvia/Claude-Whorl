"""WH017: an effect that starts a timer or a listener and never takes it away."""

import re

from ..facts.seen import Clue
from ..facts.syntax import text, unwrapped
from ..facts.variables import FUNCTIONS
from .boxes import call_box, function_picture
from .clues import clues
from .effects import effect_of, own_parts
from .rule import Hit, Rule
from .slow import chain

LISTENS = {"addEventListener": "removeEventListener", "on": "off", "addListener": "removeListener"}
"""What starts a listener, and what takes it away."""

LASTS = re.compile(r"^(window|document|globalThis|self|navigator|addEventListener)$")
"""Starts of a call on something that is still there when the component is gone."""

FOR_ONCE = re.compile(r"\bonce\b|\bsignal\b")
"""Words in the options of a listener that goes away by itself."""

HARMLESS = re.compile(r"^(set[A-Z]\w*|clearTimeout|cancelAnimationFrame|log|debug|info|warn|error)$")
"""Names of calls in a cleanup that surely don't take away a timer or a listener."""


def _look(seen):
    """
    Find what an effect starts and doesn't stop.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each effect: the names of what it starts, whether it gives back a cleanup, and whether one of them is a new
        function that no cleanup can name. The first line is the effect's.
    """
    for function, _ in seen.functions:
        for _, call in seen.calls.get(function, ()):
            effect = effect_of(call)
            if effect is None:
                continue
            cleanup, left = _cleanup(effect.run), []
            for start in own_parts(effect.run, {"call_expression"}):
                found = _left(start, effect.run, cleanup, seen.variables)
                if found is not None:
                    left.append((*found, start.start_point.row + 1))
            if left:
                data = {"starts": [name for name, _, _ in left], "cleanup": cleanup != "none"}
                data |= {"new": [new for _, new, _ in left], "every": effect.waits_on is None}
                yield Clue(function, None, data, [call.start_point.row + 1, *(line for _, _, line in left)])


def _left(start, run, cleanup, variables):
    """
    Read a call in an effect as something that is left behind.

    Parameters
    ----------
    start : tree_sitter.Node
        The call.
    run : tree_sitter.Node
        The function that the effect runs.
    cleanup : str
        As `_cleanup` gives it.
    variables : variables.Variables
        The variables of the file.

    Returns
    -------
    tuple of (str, bool) or None
        The name of what starts it, and whether it is a listener that no cleanup can name. None when it isn't a timer or a
        listener, or when something may stop it.
    """
    names = chain(start)
    if names == ["setInterval"] or names in (["window", "setInterval"], ["globalThis", "setInterval"]):
        silent = cleanup != "trusted" and "clearInterval" not in text(run)
        return ("setInterval", False) if silent else None
    stop, given = LISTENS.get(names[-1]), start.child_by_field_name("arguments").named_children
    if stop is None or len(given) < 2 or start.parent.type != "expression_statement":
        return None
    if names[-1] == "addEventListener":
        if not LASTS.match(names[0]):
            return None
    elif len(names) < 2 or names[0] == "?" or variables.made_within(_root(start), run):
        return None
    if len(given) > 2 and FOR_ONCE.search(text(given[2])[:300]):
        return None
    new = unwrapped(given[1]).type in FUNCTIONS and names[-1] == "addEventListener"
    silent = cleanup != "trusted" and stop not in text(run)
    return (names[-1], new) if new or silent else None


def _root(call):
    """
    Get the name that a call starts with.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    tree_sitter.Node
        For ``socket.on(…)``, the name ``socket``.
    """
    node = call
    while node.named_children and node.type != "identifier":
        node = node.named_children[0]
    return node


def _cleanup(run):
    """
    Tell what an effect gives back to take away what it started.

    Parameters
    ----------
    run : tree_sitter.Node
        The function that it runs.

    Returns
    -------
    str
        ``none`` when it gives nothing back, ``idle`` when it is a function that surely stops nothing, and else ``trusted``.
    """
    body = run.child_by_field_name("body")
    if body.type != "statement_block":
        return "trusted"
    given = [part.named_children[0] for part in own_parts(run, {"return_statement"}) if part.named_children]
    given = [part for part in map(unwrapped, given) if text(part) not in ("undefined", "null")]
    if not given:
        return "none"
    for part in given:
        if part.type not in ("arrow_function", "function_expression"):
            return "trusted"
        waiting = [part.child_by_field_name("body")]
        while waiting:
            node = waiting.pop()
            waiting.extend(node.named_children)
            if node.type == "call_expression" and not HARMLESS.match(chain(node)[-1]):
                return "trusted"
    return "idle"


def _hits(db):
    """
    Show each effect.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each. It is less sure for ``.on(…)``, as what it is called on may be gone when the component is.
    """
    for clue in clues(db, "WH017"):
        effect, *lines = clue.lines
        picture, starts = function_picture(db, clue.node), clue.data["starts"]
        box = call_box(picture, effect)["id"]
        path = [(box, "the effect runs")]
        path += [(box, f"calls {name} (L{line})") for name, line in zip(starts, lines, strict=True)]
        marks = [{"line": lines[0], "kind": "cause", "step": 2, "note": "nothing takes it away"}]
        marks.append({"line": effect, "kind": "effect", "step": 1, "note": "starts one more each time it runs"})
        again = "runs again after every draw" if clue.data["every"] else "runs again when a value it waits on changes"
        why = [f"The effect on L{effect} {again}, and when the component comes back."]
        if not clue.data["cleanup"]:
            why.append("It gives back no cleanup.")
        elif any(clue.data["new"]):
            why.append("The listener is a function made on the spot, so the cleanup has no way to name it.")
        else:
            why.append("Its cleanup doesn't stop it.")
        yield Hit(picture, path, why, marks, "low" if set(starts) <= {"on", "addListener"} else "high")


RULE = Rule(
    "WH017",
    "Timer or listener with no cleanup",
    "med",
    (
        "The component may be there for as long as the page is, and the effect may run only once.",
        "What it listens to may be gone together with the component.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
