"""WH031: two true/false flags that take turns, and a place that turns one on and forgets the other."""

import re
from itertools import permutations

from ..facts.seen import Clue
from ..facts.syntax import text
from ..facts.variables import FUNCTIONS
from .boxes import call_box, function_picture
from .clues import clues
from .flags import groups
from .rule import Hit, Rule

SURE = 3
"""How many places have to set the two together. With only two, it is too often chance."""


def _look(seen):
    """
    Find places that turn on one flag of a pair and say nothing of the other.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each place: the flag it turns on, the one it forgets, and how many places set both. The lines are the place's,
        then one that turns the first on and the second off, then one that does the opposite.
    """
    names = {node.id: name for name, node in seen.functions}
    for group in groups(seen):
        for one, other in permutations(group.flags, 2):
            pairs = [site for site in group.sites if one in site.values and other in site.values]
            turns = [_turn(pairs, one, other), _turn(pairs, other, one)]
            if len(pairs) < SURE or None in turns or any(site.values[one] and site.values[other] for site in pairs):
                continue
            for site in group.sites:
                if site.values.get(one) and other not in site.values and not _knows(_whole(site.around, group.owner), other):
                    data = {"on": one, "forgets": other, "places": len(pairs)}
                    yield Clue(names[site.around.id], None, data, [site.lines[one], *(turn.lines[one] for turn in turns)])


def _turn(pairs, on, off):
    """
    Find a place that turns one flag on and the other off.

    Parameters
    ----------
    pairs : list of flags.Site
        The places that set both.
    on, off : str
        The flags.

    Returns
    -------
    flags.Site or None
        The first one.
    """
    return next((site for site in pairs if site.values[on] and not site.values[off]), None)


def _whole(function, owner):
    """
    Find the outermost function of a component or a class that some code is in.

    Parameters
    ----------
    function : tree_sitter.Node
        The innermost one.
    owner : tree_sitter.Node
        The component's function, or the class.

    Returns
    -------
    tree_sitter.Node
        The function. What a request does when it is done is a part of the function that sends it.
    """
    node = function
    while node.parent is not None and node.parent != owner:
        node = node.parent
        if node.type in FUNCTIONS:
            function = node
    return function


def _knows(function, flag):
    """
    Tell whether a function has anything to do with a flag.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.
    flag : str
        The flag.

    Returns
    -------
    bool
        Whether it reads it or sets it.
    """
    return re.search(rf"\b(set)?{re.escape(flag)}\b", text(function), re.I) is not None


def _hits(db):
    """
    Show each place.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each.
    """
    for clue in clues(db, "WH031"):
        one, other, places = clue.data["on"], clue.data["forgets"], clue.data["places"]
        line, turned_on, turned_off = clue.lines
        picture = function_picture(db, clue.node)
        path = [(call_box(picture, line)["id"], f"{one} goes on (L{line}), and {other} stays as it was")]
        why = [
            f"{places} places set {one} and {other} together, and none makes both true.",
            f"L{turned_on} turns {one} on and {other} off. L{turned_off} does the opposite.",
            f"L{line} turns {one} on, and nothing in that function looks at {other} or sets it. When {other} is on, both are.",
        ]
        marks = [
            {"line": line, "kind": "cause", "step": 1, "note": f"turns {one} on and leaves {other}"},
            {"line": turned_on, "kind": "guard", "note": f"turns {one} on and {other} off"},
        ]
        yield Hit(picture, path, why, marks, code=f"{one} {other}")


RULE = Rule(
    "WH031",
    "Flags that contradict each other",
    "high",
    (
        "The function may only run when the other flag is off already.",
        "Goes by where the flags are set together. Both may be allowed to be on.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
