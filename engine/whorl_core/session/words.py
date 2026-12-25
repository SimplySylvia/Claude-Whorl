"""Say what changed, to Claude and to the person."""

from ..commands.report import SAID, count

MOST = 3
"""How many findings are named."""


def about_map(look):
    """
    Tell Claude that there is a map.

    Parameters
    ----------
    look : dict
        From `memory.Memory.last_look`.

    Returns
    -------
    str
        One line.
    """
    said = "Whorl has a map of this repo."
    if look:
        said += f" Its last look found {look['high']} High and {look['med']} Medium open."
    return said + " Its whorl_context tool says what calls a function, and what a change to it can reach."


def about_edit(new, limits):
    """
    Tell Claude what an edit brought.

    Parameters
    ----------
    new : list of dict
        The new findings, from `compare.compare`.
    limits : dict of str to list of str
        Why each rule might be wrong, by its id.

    Returns
    -------
    str
        What was found, and why it might be wrong. It asks for nothing.
    """
    lines = [f"Whorl finds {count(len(new), 'thing')} in this file that {'was' if len(new) == 1 else 'were'} not there before:"]
    for one in new[:MOST]:
        lines.append(f"{SAID[one['severity']]}: {one['title']}, {one['at']} ({one['rule']}, {one['id']})")
        lines += [f"  {number}. {text}" for number, text in enumerate(one["path"], 1)]
        lines += [f"  Might be wrong: {limit}" for limit in limits[one["rule"]]]
    if len(new) > MOST:
        lines.append(f"And {len(new) - MOST} more, which the findings tool lists.")
    return "\n".join([*lines, "This is for your information. Whorl doesn't ask for a change."])


def about_session(new, gone):
    """
    Tell the person what changed since the session started.

    Parameters
    ----------
    new, gone : list of dict
        From `compare.compare`.

    Returns
    -------
    str
        One line.
    """
    if not new and not gone:
        return "Whorl: the findings are again as they were when this session started."
    parts = []
    if new:
        named = [f"{SAID[one['severity']]} in {one['at']} ({one['title']})" for one in new[:MOST]]
        more = [f"{len(new) - MOST} more"] if len(new) > MOST else []
        parts.append(f"{len(new)} new: {', '.join([*named, *more])}")
    if gone:
        parts.append(f"{len(gone)} no longer found")
    return f"Whorl, since this session started: {'. '.join(parts)}."
