"""Say which changes are worth a picture, and which are told in words."""

from .words import findings_in

LONG = 3
"""How many steps make a new path worth one. A shorter one is a sentence."""

ORDER = ("loop", "flow", "states", "system", "platform", "function")
"""The kinds of pictures, the one that says most for its size first."""


def why(both, maps):
    """
    Say why a change is hard to follow in words.

    Parameters
    ----------
    both : changed.Both
        The picture before and after.
    maps : maps.Maps
        The two maps.

    Returns
    -------
    str
        The reason. Empty when words will do.
    """
    came = [step for step in both.steps.values() if step.how in ("new", "gone")]
    if both.kind == "platform":
        return "a part comes or goes" if came or any("fate" in (step.before or {}) for step in both.steps.values()) else ""
    if both.kind == "system":
        return "who talks to whom changes"
    if both.kind == "states":
        if not both.before:
            return "it is a new set of states" if len(both.wires) > LONG else ""
        return "a status changes in another way" if set(both.wires.values()) != {"same"} else ""
    if both.kind == "flow":
        steps = [step for step in came if not _is_exit(step)]
        if not both.before:
            return "it is a new path" if len(steps) > LONG else ""
        return "the path has other steps" if steps else ""
    if findings_in(maps.before, both.before) != findings_in(maps.after, both.after):
        return "Whorl finds something else in it"
    if both.kind == "loop" and any(map(_is_exit, came)):
        return "it ends in another way"
    return ""


def _is_exit(step):
    """
    Tell whether a step is a way out.

    Parameters
    ----------
    step : changed.Step
        The step.

    Returns
    -------
    bool
        Whether a path or a loop ends there.
    """
    return "exit" in (step.after or step.before).get("tags", ())


def sort(changed, maps):
    """
    Part the changes that are worth a picture from the others.

    Parameters
    ----------
    changed : list of tuple of (str, changed.Both)
        From `changed.changed_pictures`.
    maps : maps.Maps
        The two maps.

    Returns
    -------
    worth : list of tuple of (str, changed.Both, str)
        Those, the best first, each with the reason. A platform that would lose something goes before all others.
    rest : list of tuple of (str, changed.Both)
        The others.
    """
    reasons = {id: why(both, maps) for id, both in changed}
    loses = {id for id, both in changed if any("fate" in (step.before or {}) for step in both.steps.values())}
    worth = [(id, both, reasons[id]) for id, both in changed if reasons[id]]
    worth.sort(key=lambda one: (one[0] not in loses, ORDER.index(one[1].kind)))  # those of one kind stay in their order
    return worth, [one for one in changed if not reasons[one[0]]]
