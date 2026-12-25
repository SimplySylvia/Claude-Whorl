"""WH030: true/false flags that together say one thing."""

from itertools import combinations

from ..facts.seen import Clue
from .boxes import call_box, function_picture
from .clues import clues
from .flags import groups
from .rule import Hit, Rule

ENOUGH = 3
"""How many flags one condition has to read together."""

MOST_TOLD = 4
"""How many of the places a finding names, at most."""


def _look(seen):
    """
    Find components and classes whose flags act as one status.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each component or class: its flags, what each place sets them to, and the flags that one condition reads. The
        lines are those of the places, and then of the condition.
    """
    names = {node.id: name for name, node in seen.functions}
    for group in groups(seen):
        flags, sites = _set_as_one(group)
        read, line = max(group.reads, key=lambda read: len(read[0]), default=([], None))
        read = read if len(read) >= ENOUGH else []
        if sites:
            sets = [{flag: site.values[flag] for flag in flags if flag in site.values} for site in sites]
            lines = [min(site.lines[flag] for flag in values) for site, values in zip(sites, sets, strict=True)]
            data = {"flags": flags, "sets": sets, "read": read}
            yield Clue(names[sites[0].around.id], None, data, [*lines, *([line] if read else [])])
        elif read:
            yield Clue(names[_function_at(seen, line)], None, {"flags": read, "sets": [], "read": read}, [line])


def _set_as_one(group):
    """
    Find the flags of a group that are set together, one going on as another goes off.

    Parameters
    ----------
    group : flags.Group
        The flags of a component or a class.

    Returns
    -------
    list of str
        The flags, in the order of the code. Empty when no two are.
    list of flags.Site
        The places that set two of them or more.
    """
    found = set()
    for one, other in combinations(group.flags, 2):
        values = [(site.values[one], site.values[other]) for site in group.sites if one in site.values and other in site.values]
        if len(set(values)) > 1 and (True, True) not in values and any(a != b for a, b in values):
            found |= {one, other}
    flags = [flag for flag in group.flags if flag in found]
    return flags, [site for site in group.sites if len(found & set(site.values)) > 1]


def _function_at(seen, line):
    """
    Find the function that a line is in.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.
    line : int
        The line.

    Returns
    -------
    int
        The id of the smallest one.
    """
    around = [node for _, node in seen.functions if node.start_point.row < line <= node.end_point.row + 1]
    return min(around, key=lambda node: node.end_byte - node.start_byte).id


def _hits(db):
    """
    Show the flags of each component or class.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each. Less sure when no two flags take turns.
    """
    for clue in clues(db, "WH030"):
        flags, sets, read = clue.data["flags"], clue.data["sets"], clue.data["read"]
        picture = function_picture(db, clue.node)
        box, first = call_box(picture, clue.lines[0])["id"], clue.lines[0]
        why, marks = [], []
        if sets:
            places = [f"L{line} makes {_said(values)}" for line, values in zip(clue.lines, sets)]
            more = f", and {len(places) - MOST_TOLD} more" if len(places) > MOST_TOLD else ""
            why.append(f"{_listed(flags)} are set together in {len(places)} places: {'; '.join(places[:MOST_TOLD])}{more}.")
            if all(sum(values.values()) < 2 for values in sets):
                why.append("None of these places makes two of them true, so together they say one thing.")
            marks = [{"line": line, "kind": "effect", "note": f"makes {_said(values)}"} for line, values in zip(clue.lines, sets)]
            marks[0] |= {"kind": "cause", "step": 1}
            path = [(box, f"{_said(sets[0])} (L{first})")]
        if read:
            line = clue.lines[-1]
            why.append(f"The condition on L{line} reads {_listed(read)} together.")
            why.append(f"{len(read)} flags can be on and off in {2 ** len(read)} ways.")
            if not sets:
                path = [(box, f"reads {_listed(read)} together (L{line})")]
                marks = [{"line": line, "kind": "cause", "step": 1, "note": f"reads {len(read)} flags as one"}]
        yield Hit(picture, path, why, marks, confidence="high" if _takes_turns(sets) else "low")


def _takes_turns(sets):
    """
    Tell whether two flags are each on while the other is off.

    Parameters
    ----------
    sets : list of dict of str to bool
        What each place sets the flags to.

    Returns
    -------
    bool
        Whether one place turns the first on and the second off, and another does the opposite.
    """
    turns = {(on, off) for values in sets for on in values for off in values if values[on] and not values[off]}
    return any((off, on) in turns for on, off in turns)


def _said(values):
    """
    Write what flags are set to.

    Parameters
    ----------
    values : dict of str to bool
        The new value of each.

    Returns
    -------
    str
        Such as ``loading true and failed false``.
    """
    return _listed([f"{flag} {'true' if value else 'false'}" for flag, value in values.items()])


def _listed(words):
    """
    Write a list the way people say it.

    Parameters
    ----------
    words : list of str
        The words.

    Returns
    -------
    str
        Such as ``a, b and c``.
    """
    return " and ".join([", ".join(words[:-1]), words[-1]]) if len(words) > 1 else words[0]


RULE = Rule(
    "WH030",
    "True/false flags that act as one status",
    "med",
    (
        "Goes by where the flags are set and read. They may still be separate facts that happen to change together.",
        "Sees flags in React's useState and in the fields of a class, not those in a store or a reducer.",
    ),
    _hits,
    look=_look,
)
"""The rule."""
