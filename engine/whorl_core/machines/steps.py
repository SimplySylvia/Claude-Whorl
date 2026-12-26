"""Find loops that go through steps: a variable says what the next turn does."""

from ..facts.seen import Clue
from ..facts.syntax import text, unwrapped
from ..facts.variables import FUNCTIONS, within
from ..rules.states import uses
from .before import Value, before, fixed


def look_at_steps(seen, plain):
    """
    Find each ``let`` that a loop compares with fixed values, and sets to others for a later turn.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.
    plain : collections.abc.Callable
        Writes down a `before.Before`, as `look` does.

    Yields
    ------
    facts.seen.Clue
        One for each, as `look.look` gives a state variable, with ``how`` as ``loop``. The variable has to have at least two values in
        comparisons and two that are set, all inside the loop, and nothing else may be put in it.
    """
    nodes, done = dict(seen.functions), set()
    for function, _, loop in seen.loops:
        found = {}
        for value, other, sets in uses(loop):
            value = unwrapped(value)
            if value.type == "identifier":
                found.setdefault(text(value), []).append((value, other, sets))
        for name, places in found.items():
            compared, given = ({fixed(other) for _, other, sets in places if sets == wanted} for wanted in (False, True))
            made = _made(name, loop, nodes[function])
            if made is None or made.id in done or len(compared - {None}) < 2 or len(given) < 2 or None in given:
                continue
            start, places = unwrapped(made.child_by_field_name("value")), _all_places(seen, nodes[function], made)
            if places is None or start is not None and fixed(start) is None:
                continue
            done.add(made.id)
            used, lines = [], []
            for value, other, sets in places:
                known = Value(lambda part, name=name: part.type == "identifier" and text(part) == name)
                used.append([function, fixed(other), sets, plain(before(value.parent, nodes[function], known)) if sets else {}])
                lines.append(value.start_point.row + 1)
            data = {"name": name, "how": "loop", "type": ["string"], "start": start and fixed(start), "uses": used}
            yield Clue(function, None, data, [made.start_point.row + 1, *lines])


def _made(name, loop, function):
    """
    Find where a function makes a variable that lives longer than a turn of a loop.

    Parameters
    ----------
    name : str
        The variable's name.
    loop : tree_sitter.Node
        The loop.
    function : tree_sitter.Node
        The function around it.

    Returns
    -------
    tree_sitter.Node or None
        The part of the ``let``. None when there is none, or several, or it is in the loop.
    """
    found, waiting = [], [function]
    while waiting:
        node = waiting.pop()
        if node.type == "variable_declarator" and text(node.child_by_field_name("name")) == name:
            found.append(node)
        if node == function or node.type not in FUNCTIONS:
            waiting.extend(node.named_children)
    if len(found) != 1 or within(found[0], loop.child_by_field_name("body")) or text(found[0].parent.children[0]) != "let":
        return None
    return found[0]


def _all_places(seen, function, made):
    """
    List every place that compares or sets a variable.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.
    function : tree_sitter.Node
        The function that makes it.
    made : tree_sitter.Node
        Where it does.

    Returns
    -------
    list of tuple of (tree_sitter.Node, tree_sitter.Node, bool) or None
        As `rules.states.uses` gives them, those with a fixed value only. None when something else may be put in it, as with
        ``step += 1`` or a function inside this one that sets it.
    """
    name = made.child_by_field_name("name")
    here = [(unwrapped(value), other, sets) for value, other, sets in uses(function)]
    mine = [one for one in here if one[0].type == "identifier" and text(one[0]) == text(name) and seen.variables.same(one[0], name)]
    sets = [value.start_byte for value, other, sets in mine if sets and fixed(other)]
    if any(place.start_byte not in sets for place in seen.variables.written(name)):
        return None
    return [one for one in mine if fixed(one[1])]
