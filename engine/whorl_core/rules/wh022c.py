"""WH022c: one request for each item of a list, all at the same moment."""

import re

from ..facts.seen import Clue
from ..facts.syntax import given, text, unwrapped
from ..facts.variables import FUNCTIONS
from .boxes import call_box, function_picture
from .clues import clues
from .effects import own_parts
from .promises import is_short, shares_a_line
from .rule import Hit, Rule
from .slow import STORES, WEB, chain, outside

LIMITS = re.compile(r"limit|sema(phore)?\b|acquire|throttle|queue|concurren", re.I)
"""Words in code that lets only a few run at once."""


def _look(seen):
    """
    Find ``Promise.all(items.map(…))`` where each item reaches outside the program.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each: the list, what is called for each item, and whether that is a request over the web.
    """
    for function, _ in seen.functions:
        for _, call in seen.calls.get(function, ()):
            if chain(call) not in (["Promise", "all"], ["Promise", "allSettled"]):
                continue
            handed = given(call)
            made = unwrapped(handed[0]) if handed else None
            if made is None or made.type != "call_expression" or chain(made)[-1] != "map":
                continue
            over = unwrapped(made.child_by_field_name("function")).child_by_field_name("object")
            run = [unwrapped(part) for part in given(made)[:1]]
            if over is None or is_short(over) or not run or run[0].type not in FUNCTIONS or LIMITS.search(text(run[0])):
                continue
            inside = own_parts(run[0], {"call_expression"})
            asks = next((part for part in inside if _is_far(part)), None)
            if asks is not None:
                data = {"list": " ".join(text(over).split())[:60], "call": ".".join(chain(asks)), "web": _is_web(asks)}
                yield Clue(function, None, data, [call.start_point.row + 1, asks.start_point.row + 1])


def _is_far(call):
    """
    Tell whether a call goes to another machine, and may do so many times at once.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    bool
        False for a file, and for a connection that takes one thing at a time.
    """
    names = chain(call)
    far = WEB.match(names[0]) or any(STORES.search(name) for name in names[:-1])
    return bool(far) and outside(call) is not None and not shares_a_line(names)


def _is_web(call):
    """
    Tell whether a call sends a request over the web.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    bool
        Whether it does. A database has a pool that lets only a few through at once.
    """
    return WEB.match(chain(call)[0]) is not None


def _hits(db):
    """
    Show each list.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each. It is less sure for a database, whose pool makes the rest wait.
    """
    for clue in clues(db, "WH022c"):
        first, line = clue.lines
        over, name, picture = clue.data["list"], clue.data["call"], function_picture(db, clue.node)
        path = [(call_box(picture, first)["id"], f"goes through {over} at once")]
        path.append((call_box(picture, line)["id"], f"{name}, for every item at the same moment"))
        marks = [{"line": first, "kind": "cause", "step": 1, "note": "as many at once as the list is long"}]
        if line != first:
            marks.append({"line": line, "kind": "effect", "step": 2, "note": "one for each item"})
        why = [f"Promise.all on L{first} starts {name} for each item of {over} and waits for all of them."]
        why.append("Nothing limits how many run at once, or cuts the list into parts.")
        yield Hit(picture, path, why, marks, "high" if clue.data["web"] else "low")


RULE = Rule(
    "WH022c",
    "As many requests at once as a list is long",
    "med",
    (
        "The list may never have more than a few items.",
        "What it calls may let only a few through at once.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
