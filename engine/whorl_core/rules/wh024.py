"""WH024: an answer that every request works out again when it leaves the cache."""

import re

from ..facts.seen import Clue
from ..facts.syntax import given, is_awaited, text
from .boxes import call_box, function_picture
from .clues import clues
from .rule import Hit, Rule
from .slow import asks_through, chain, outside
from .starts import Starts

CACHE = re.compile(r"(redis|cache|kv|memcached?|valkey|upstash)$", re.I)
"""The last word of the name of a cache that all copies of the app share."""

GETS = re.compile(r"^(get|getJSON|hget|getItem|fetch)$", re.I)
"""Methods that read one thing from it."""

SETS = re.compile(r"^(set|setex|psetex|put|hset|setJSON|setItem)$", re.I)
"""Methods that write one thing to it."""

ALONE = re.compile(r"lock|mutex|semaphore|single_?flight|in_?flight|pending|dedupe|coalesce|stale|\bNX\b|setnx", re.I)
"""Words in a function that lets one request do the work for all, or gives the others an old answer."""

RARE = re.compile(r"/(cron|webhooks?|jobs?|queues?|workers?|tasks?)(/|$)", re.I)
"""Addresses that a timer or another program asks, one at a time."""


def _look(seen):
    """
    Find functions that look in a cache, work the answer out when it isn't there, and put it there.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each: the ``cache``, the number of the first call between that asks for something outside, or None, and ``then``,
        the numbers of the other calls between, which may do so further on. Its lines are those of the look and of the write, and
        then that of each call between.
    """
    nodes = dict(seen.functions)
    for function, calls in seen.calls.items():
        looks = [(at, call) for at, call in calls if _is(call, GETS) and is_awaited(call)]
        if not looks or ALONE.search(text(nodes[function])):
            continue
        for start, look in looks:
            key = text(given(look)[0])
            write = next(((at, call) for at, call in calls if at > start and _is(call, SETS) and text(given(call)[0]) == key), None)
            if write and chain(look)[:-1] == chain(write[1])[:-1]:
                between = [(at, call) for at, call in calls if start < at < write[0] and not CACHE.search(chain(call)[0])]
                asks = next((at for at, call in between if outside(call) == "asks"), None)
                lines = [call.start_point.row + 1 for call in (look, write[1], *(call for _, call in between))]
                data = {"cache": ".".join(chain(look)[:-1]), "asks": asks, "then": [at for at, _ in between]}
                yield Clue(function, None, data, lines)
                break


def _is(call, methods):
    """
    Tell whether a call is one of a cache.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.
    methods : re.Pattern
        The methods that count.

    Returns
    -------
    bool
        Whether it is, with something to look for.
    """
    names = chain(call)
    return len(names) > 1 and bool(methods.match(names[-1]) and CACHE.search(names[-2]) and given(call))


def _hits(db):
    """
    Show each such function that a request leads to.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each. When what is between never leaves the program, it is cheap and isn't reported.
    """
    starts = None
    for clue in clues(db, "WH024"):
        starts = starts or Starts(db)
        route = starts.of(clue.node).get("route")
        found = _work(db, clue) if route and not RARE.search(route.path) else None
        if not found:
            continue
        line, way = found
        look, write = clue.lines[:2]
        picture = function_picture(db, clue.node)
        path = [
            (call_box(picture, look)["id"], f"looks in {clue.data['cache']} (L{look})"),
            (call_box(picture, line)["id"], f"asks {way[-1]} when it isn't there"),
            (call_box(picture, write)["id"], f"puts the answer in {clue.data['cache']} (L{write})"),
        ]
        why = [
            f"{route.method} {route.path} leads here, so many requests can run this at the same moment.",
            "When the answer leaves the cache, each of them finds nothing and asks again, until the first one has put it back.",
            "Nothing in the function makes the others wait or gives them an older answer.",
        ]
        marks = [
            {"line": look, "kind": "effect", "step": 1, "note": "finds nothing"},
            {"line": line, "kind": "cause", "step": 2, "note": "every request that found nothing asks this"},
            {"line": write, "kind": "effect", "step": 3, "note": "only now the others can find it"},
        ]
        yield Hit(picture, path, why, marks, "med")


def _work(db, clue):
    """
    Find the slow part between the look and the write.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    clue : clues.Kept
        What `_look` noted.

    Returns
    -------
    tuple of (int, list of str) or None
        The line of the call, and the calls from there to the one that asks, each with its file and line. None when there is none.
    """
    for at, line in zip(clue.data["then"], clue.lines[2:], strict=True):
        [(name, target)] = db.execute("SELECT name, to_node FROM calls WHERE caller = ? AND number = ?", (clue.node, at))
        if at == clue.data["asks"]:
            return line, [f"{name} ({clue.file}:{line})"]
        if target and (way := asks_through(db, target)):
            return line, way
    return None


RULE = Rule(
    "WH024",
    "Answer that every request works out again at once",
    "med",
    (
        "The cache may be filled again before the answer leaves it.",
        "It may be asked for too rarely for two requests to meet.",
        "The cache may let only one request through by itself.",
    ),
    _hits,
    on=False,
    look=_look,
)
"""The rule."""
