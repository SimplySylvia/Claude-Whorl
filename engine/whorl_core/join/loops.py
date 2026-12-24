"""Say what each loop is for, from its shape and the names in it."""

import re

PAGE = re.compile(r"cursor|page|offset|hasmore|has_more|hasnext|has_next|nexttoken|next_token|continuation", re.I)
"""Names of what says whether there is another page."""

TRIES = re.compile(r"attempt|retr(y|ies)|tries", re.I)
"""Names of what counts attempts."""

WAIT = re.compile(r"^(sleep|delay|wait|pause)|^setTimeout$|^setInterval$|timeout$", re.I)
"""Names of functions that only let time pass."""


def kind_of(function, number, inner_calls):
    """
    Choose the kind of a loop. The first that fits is used.

    Parameters
    ----------
    function : dict
        The facts of the function it is in.
    number : int
        Its number there.
    inner_calls : list of str
        What the functions made inside the function call, such as the ``setTimeout`` in ``new Promise(…)``.

    Returns
    -------
    str
        ``retry``: a failure leads to another turn and success leaves. ``pagination``: it waits for something and decides on
        a cursor or a page. ``poll``: it waits a while between turns. ``iteration``: it goes through items or counts.
        ``other``: none of these.
    """
    loop = function["loops"][number]
    head = loop["blocks"][0]["text"]
    items = loop["kind"].startswith("for-")
    own = [call for call in function["calls"] if call["loop"] == number and call["await"]]
    if _retries(loop["blocks"], strict=items or not TRIES.search(head)):
        return "retry"
    counted = loop["kind"] == "for" and head
    decides = [block.get("text", "") for block in loop["blocks"] if block["kind"] in ("head", "if")]
    if own and not items and not counted and PAGE.search(" ".join(decides)):
        return "pagination"
    names = [call["to"].split(".")[-1] for call in own]
    if "Promise" in names:
        names += inner_calls
    if not items and any(WAIT.search(name) for name in names):
        return "poll"
    return "iteration" if counted or items else "other"


def is_async(function, number):
    """
    Tell whether a loop waits for something in its turns.

    Parameters
    ----------
    function : dict
        The facts of the function it is in.
    number : int
        Its number there.

    Returns
    -------
    bool
        Whether there is an ``await`` in it or in a loop inside it.
    """
    inside = _within(function["loops"], number)
    waits = any(function["loops"][i]["await"] for i in inside)
    return waits or any(call["await"] and call["loop"] in inside for call in function["calls"])


def _within(loops, number):
    """
    List a loop and the loops inside it.

    Parameters
    ----------
    loops : list of dict
        Every loop of the function. One inside another comes after it.
    number : int
        The loop.

    Returns
    -------
    set of int
        Their numbers.
    """
    inside = {number}
    for i, loop in enumerate(loops):
        if loop["in"] in inside:
            inside.add(i)
    return inside


def _retries(blocks, strict):
    """
    Tell whether a loop tries again after a failure.

    Parameters
    ----------
    blocks : list of dict
        The loop's blocks.
    strict : bool
        Whether going round again after a success rules it out. It doesn't when the loop counts attempts.

    Returns
    -------
    bool
        Whether some ``try`` can leave the loop when it works, and leads back to the start when it fails.
    """
    for block in blocks:
        if block["kind"] == "try":
            error = [to for to, how in block["next"] if how == "error"]
            works = [to for to, how in block["next"] if how != "error"]
            fails, succeeds = _reached(blocks, error), _reached(blocks, works)
            if 0 in fails and {"out", "return"} & succeeds and not (strict and 0 in succeeds):
                return True
    return False


def _reached(blocks, starts):
    """
    Follow the ways from some blocks until the turn ends.

    Parameters
    ----------
    blocks : list of dict
        The loop's blocks.
    starts : list of (int or str)
        Where to start.

    Returns
    -------
    set of (int or str)
        Every block and way out that can be reached before the next turn. 0 stands for the next turn.
    """
    found, waiting = set(), list(starts)
    while waiting:
        block = waiting.pop()
        if block not in found:
            found.add(block)
            if block and isinstance(block, int):
                waiting += [to for to, how in blocks[block]["next"] if how != "error"]
    return found
