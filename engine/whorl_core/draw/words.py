"""What a picture says in words: its titles, and the text for those who can't see it."""

from ..layout.folders import counted

SAID = {"new": "new", "gone": "goes away", "changed": "changed"}
"""The word on a box, by what became of it."""

PARTS = {"states": "state", "system": "part", "platform": "part"}
"""What a box is called, by the kind of picture. It is a step in all others."""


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
    if both.kind == "system":
        return f"Who talks to whom in {both.after['graph']['title']}"
    if both.kind == "states":
        return f"The states of {both.after['graph']['title']}"
    return f"Where it runs: {both.after['graph']['title']}" if both.kind == "platform" else both.after["graph"]["title"]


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
        What Whorl finds there. When it finds nothing in either half, how many steps change, or for states how many moves.
    """
    found = {side: findings_in(getattr(maps, side), getattr(both, side)) for side in ("before", "after")}
    if any(found.values()) and both.sides != ("after",):
        return f"Whorl finds: {', '.join(found[half])}" if found[half] else "Whorl finds nothing here"
    fates = {} if half == "after" else _fates(both)
    if fates:
        return ". ".join(f"{fate[0].upper()}{fate[1:]}: {', '.join(names)}" for fate, names in fates.items())
    if both.kind == "states" and both.before:  # what counts there is which one follows which
        moves = list(both.wires.values()).count("gone" if half == "before" else "new")
        if half == "after":
            return counted(moves, "new move") if moves else "No new move"
        return f"{counted(moves, 'move')} {'goes' if moves == 1 else 'go'} away" if moves else "Every move stays"
    ways = ("gone", "changed") if half == "before" else ("new", "changed")
    many = sum(step.how in ways for step in both.steps.values())
    part = PARTS.get(both.kind, "step")
    if both.sides == ("after",):
        joined = sum(how == "new" for how in both.wires.values())
        return (
            "All of it is new"
            if not both.before
            else f"{counted(many, f'new {part}')}"
            if many
            else f"{counted(joined, 'new connection')}"
        )
    if not many:
        return f"The same {part}s, joined in another way" if half == "after" else f"Every {part} stays"
    if half == "after":
        return f"{counted(many, part)} new or changed"
    return f"{counted(many, part)} {'changes or goes away' if many == 1 else 'change or go away'}"


def _fates(both):
    """
    Collect the parts of a platform that would be lost.

    Parameters
    ----------
    both : changed.Both
        The picture before and after.

    Returns
    -------
    dict of str to list of str
        Their names, by what would become of them.
    """
    found = {}
    for step in both.steps.values():
        if step.before and "fate" in step.before:
            found.setdefault(step.before["fate"], []).append(step.before["label"])
    return dict(sorted(found.items()))


def findings_in(taken, picture):
    """
    List what Whorl finds in a picture.

    Parameters
    ----------
    taken : history.changes.Taken
        The map it is on.
    picture : dict or None
        The picture.

    Returns
    -------
    list of str
        The title of each finding, once.
    """
    if not picture:
        return []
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
    alone, file = both.sides == ("after",), both.place[0]
    part = PARTS.get(both.kind, "step")
    parts = [f"{titles['title']}{'' if alone else ', before and after'}{f', in {file}' if file else ''}."]
    for half, ways in (("before", ("gone", "changed")), ("after", ("new", "changed"))):
        if half not in both.sides:
            continue
        steps = [(getattr(both.steps[name], half), both.steps[name].how) for name in names]
        labels = [box["label"] + (f" ({box.get('fate') or SAID[how]})" if how in ways else "") for box, how in steps if box]
        parts.append(f"{'' if alone else f'{half.capitalize()}: '}{titles[half]}. The {part}s are {'; '.join(labels)}.")
        if both.kind in PARTS:
            wires = [
                f"{getattr(both.steps[start], half)['label']} to {getattr(both.steps[end], half)['label']}{f' ({SAID[how]})' if how in ways else ''}"
                for (start, end, _), how in both.wires.items()
                if how in ("same", *ways) and start in names and end in names
            ]
            joined = "moves" if both.kind == "states" else "connections"
            parts.append(f"The {joined} are {'; '.join(wires)}." if wires else "Nothing is connected.")
    if rest := left_out(both, names):
        parts.append(f"{rest}.")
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
    part, small = PARTS.get(both.kind, "step"), both.after["graph"].get("note", "")
    rest = [step.how for name, step in both.steps.items() if name not in names]
    changed = len(rest) - rest.count("same")
    same = rest.count("same")
    said = [f"{counted(same, part)} that {'stays' if same == 1 else 'stay'} the same"] if same else []
    said += [f"{counted(changed, 'more change')}"] if changed else []
    if small.endswith(" not drawn"):  # the map leaves some out too
        said.append(small.removesuffix(" not drawn"))
    return f"Not drawn: {' and '.join(said)}" if said else ""


def losses(lost):
    """
    Say which databases, buckets and queues a change would delete or make anew.

    Parameters
    ----------
    lost : list of platform.lost.Lost
        What would be lost.

    Returns
    -------
    list of str
        A sentence for each. A description of the change starts with them.
    """
    said = []
    for one in lost:
        what = f"the {one.part.sort} “{one.part.name}” ({one.part.about or one.part.sort})"
        if one.how == "deleted":
            said.append(f"This change would delete {what} and what is in it: {one.why} ({one.file}:{one.line}).")
        else:
            said.append(f"This change would replace {what} with an empty one: {one.why} ({one.file}:{one.line}).")
    return list(dict.fromkeys(said))  # several environments can use the same files
