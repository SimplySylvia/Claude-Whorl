"""What a picture says in words: its titles, and the text for those who can't see it."""

from ..layout.folders import counted

SAID = {"new": "new", "gone": "goes away", "changed": "changed"}
"""The word on a box, by what became of it."""


def title_of(both):
    """
    Name a picture.

    Parameters
    ----------
    both : changed.Both
        The picture before and after.

    Returns
    -------
    str
        What it shows, such as ``for (attempt <= 5) · pay.ts:4``.
    """
    return both.after["graph"]["title"]


def subtitle(both, maps, half):
    """
    Say in a line what one half shows.

    Parameters
    ----------
    both : changed.Both
        The picture before and after.
    maps : maps.Maps
        The two maps.
    half : str
        ``before`` or ``after``.

    Returns
    -------
    str
        What Whorl finds there. When it finds nothing in either half, how many steps change.
    """
    found = {side: findings_in(getattr(maps, side), getattr(both, side)) for side in ("before", "after")}
    if any(found.values()):
        return f"Whorl finds: {', '.join(found[half])}" if found[half] else "Whorl finds nothing here"
    ways = ("gone", "changed") if half == "before" else ("new", "changed")
    many = sum(step.how in ways for step in both.steps.values())
    if not many:
        return "The same steps, joined in another way" if half == "after" else "Every step stays"
    if half == "after":
        return f"{counted(many, 'step')} new or changed"
    return f"{counted(many, 'step')} {'changes or goes away' if many == 1 else 'change or go away'}"


def findings_in(taken, picture):
    """
    List what Whorl finds in a picture.

    Parameters
    ----------
    taken : history.changes.Taken
        The map it is on.
    picture : dict
        The picture.

    Returns
    -------
    list of str
        The title of each finding, once.
    """
    id = picture["graph"]["id"]
    return sorted({one["title"] for one in taken.findings.values() if any(level["graph"] == id for level in one["stack"])})


def alt_text(both, names, titles):
    """
    Say in words what the picture shows.

    Parameters
    ----------
    both : changed.Both
        The picture before and after.
    names : list of str
        The steps that are drawn.
    titles : dict of str to str
        The words above it: ``title``, ``before`` and ``after``.

    Returns
    -------
    str
        A few sentences. They name every step that changes, and how the rest goes.
    """
    parts = [f"{titles['title']}, before and after, in {both.after['graph']['file']}."]
    for half, ways in (("before", ("gone", "changed")), ("after", ("new", "changed"))):
        steps = [(getattr(both.steps[name], half), both.steps[name].how) for name in names]
        labels = [f"{box['label']}{f' ({SAID[how]})' if how in ways else ''}" for box, how in steps if box]
        parts.append(f"{half.capitalize()}: {titles[half]}. The steps are {'; '.join(labels)}.")
    return " ".join(parts)


def left_out(both, names):
    """
    Say how much of a big change isn't drawn.

    Parameters
    ----------
    both : changed.Both
        The picture before and after.
    names : list of str
        The steps that are drawn.

    Returns
    -------
    str
        A line. Empty when everything is there.
    """
    rest = [step.how for name, step in both.steps.items() if name not in names]
    changed = len(rest) - rest.count("same")
    same = rest.count("same")
    said = [f"{counted(same, 'step')} that {'stays' if same == 1 else 'stay'} the same"] if same else []
    said += [f"{counted(changed, 'more change')}"] if changed else []
    return f"Not drawn: {' and '.join(said)}" if said else ""
