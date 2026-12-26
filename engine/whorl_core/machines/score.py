"""Say how sure it is that a value acts as a state."""

import re
from typing import NamedTuple

from .carriers import Carrier, carriers

SURE = 5
"""The score of a state machine."""

POSSIBLE = 3
"""The score of a possible one."""

STATUS = re.compile(r"(status|state|phase|stage|step|mode|lifecycle)$", re.I)
"""Names that say a value is a state."""

FLAG = re.compile(r"(is|has)[A-Z_]")
"""Names that say a value is true or false."""

HANDED = re.compile(r"(Props|Input|Args|Options|Params)\.")
"""Types of what a function is handed. Its caller holds the state."""


class Machine(NamedTuple):
    """
    A value that acts as a state, or possibly does.

    Attributes
    ----------
    carrier : carriers.Carrier
        The value.
    score : int
        3 or more. From 5 it is a state machine.
    why : str
        What the score is made of.
    states : list of str
        Its names: those of its type, and then others that the code uses. For flags, the flags.
    """

    carrier: Carrier
    score: int
    why: str
    states: list


def machines(db):
    """
    List what acts as a state in a repo.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    list of Machine
        The highest score first, and then by name and file.
    """
    found = []
    for carrier in carriers(db):
        points = _points(carrier)
        score = sum(count for _, count in points)
        if not any(use.how != "compares" and use.state for use in carrier.uses):
            score = min(score, SURE - 1)
        if score < POSSIBLE or not _is_state(carrier):
            continue
        used = [use.state for use in carrier.uses if use.state] if carrier.kind != "flags" else []
        states = list(dict.fromkeys([*(carrier.declared or ()), *used]))
        why = " · ".join(f"{what} {count:+}" for what, count in points)
        found.append(Machine(carrier, score, why, [state.strip('"') for state in states]))
    return sorted(found, key=lambda one: (-one.score, one.carrier.name, one.carrier.file, one.carrier.line))


def _points(carrier):
    """
    Count the signs that a value is a state.

    Parameters
    ----------
    carrier : carriers.Carrier
        The value.

    Returns
    -------
    list of tuple of (str, int)
        Each sign that is there, and its points.
    """
    flags = carrier.kind == "flags"
    fixed = {use.state for use in carrier.uses if use.how != "compares" and use.state}
    setters = {use.node for use in carrier.uses if use.how != "compares" and use.state}
    looks = carrier.reads if flags else len({(use.file, use.line) for use in carrier.uses if use.how == "compares"})
    named = any(FLAG.match(flag) for flag in carrier.declared) if flags else STATUS.search(carrier.name)
    loose = not carrier.declared and any(use.how == "sets" and not use.state for use in carrier.uses)
    if flags and looks < 2 and sum("," in use.state for use in carrier.uses) > 1:  # set together, and each looked at by itself
        looks += carrier.asks
    read = "conditions that read them" + (" together" if looks == carrier.reads else "")
    signs = [
        (carrier.declared and not flags, f"a type with {len(carrier.declared or ())} names", 3),
        (len(fixed) > 1, f"{len(fixed)} {'combinations' if flags else 'names'} set", 2),
        (looks > 1, f"{looks} {read if flags else 'comparisons'}", 2),
        (len(setters) > 1, f"set in {len(setters)} functions", 1),
        (carrier.kind == "column", "kept in the database", 2),
        (named, "named like a flag" if flags else "named like a status", 1),
        (carrier.kind == "loop", "says what the next turn of a loop does", 1),
        (loose, "also set to other values", -4),
    ]
    return [(what, count) for there, what, count in signs if there]


def _is_state(carrier):
    """
    Tell whether a value with a high enough score can be a state at all.

    Parameters
    ----------
    carrier : carriers.Carrier
        The value.

    Returns
    -------
    bool
        False for one that nothing changes, that lives inside one function, or that is handed in from outside.
    """
    uses, status = carrier.uses, bool(STATUS.search(carrier.name))
    fixed = {use.state for use in uses if use.how != "compares" and use.state}
    looks = {use.line for use in uses if use.how == "compares"}
    if carrier.kind == "flags":
        return carrier.reads > 1 or sum("," in use.state for use in uses) > 1
    if carrier.kind == "let" and len({use.node for use in uses}) < 2:
        return False
    if carrier.kind == "column":
        return len(fixed) + len(carrier.declared or ()) > 1
    if carrier.kind == "field":
        changes = any(use.how == "sets" for use in uses)
        if not (status or changes) or (not fixed and HANDED.search(carrier.name)):
            return False
    if not carrier.declared and not status and (len(fixed) < 2 or len(looks) < 2):
        return False
    return len(fixed) + len(looks) > 1
