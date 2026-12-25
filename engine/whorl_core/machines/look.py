"""Note the values in one file that may act as a state, and what the file does with each."""

import re

from ..facts.seen import Clue
from ..facts.syntax import given, text, unwrapped
from ..facts.variables import FUNCTIONS
from ..rules.flags import groups
from ..rules.slow import chain
from ..rules.states import TEXT, named, parts, uses

NOTED_AS = "machines"
"""What the clues are kept under, where a rule has its id."""

RETURNS = re.compile(r":\s*(?:Promise<)?\s*(\w+)\s*>?")
"""A function's return type, when it is one type by its name."""


def look(seen):
    """
    Find what may act as a state.

    Parameters
    ----------
    seen : facts.seen.Seen
        A file.

    Yields
    ------
    facts.seen.Clue
        One for each status in a new object of a known type: ``of``, ``field`` and ``state``. One for each state variable:
        its ``name``, its type, and what each use of it does. And one for each group of ``flags``.
    """
    variables = []
    for function, node in seen.functions:
        for part in _inside(node):
            if part.type == "variable_declarator":
                variables += _variable(function, part)
            for owner, made in _objects(node, part):
                for pair in made.named_children:
                    state = named(pair.child_by_field_name("value")) if pair.type == "pair" else None
                    if state:
                        data = {"of": owner, "field": text(pair.child_by_field_name("key")), "state": state}
                        yield Clue(function, None, data, [pair.start_point.row + 1])
    if variables:
        yield from _followed(seen, variables)
    names = {node.id: name for name, node in seen.functions}
    for group in groups(seen):
        yield from _flags(group, names)


def _inside(function):
    """
    Go through a function's own code.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.

    Yields
    ------
    tree_sitter.Node
        Each part, in the order of the code, without what is in the functions made there.
    """
    waiting = [function]
    while waiting:
        node = waiting.pop()
        yield node
        if node == function or node.type not in FUNCTIONS:
            waiting.extend(reversed(node.named_children))


def _objects(function, node):
    """
    Find a new object whose type the code says.

    Parameters
    ----------
    function : tree_sitter.Node
        The function it is in.
    node : tree_sitter.Node
        A part of the function.

    Yields
    ------
    tuple of (str, tree_sitter.Node)
        The type's name and the object, for ``const job: Job = {…}`` and for what a function with a return type gives back.
    """
    if node.type == "variable_declarator":
        value, kind = unwrapped(node.child_by_field_name("value")), node.child_by_field_name("type")
        of = parts(kind) if kind is not None else None
        if value is not None and value.type == "object" and of and len(of) == 1:
            yield of[0], value
    elif node.type == "return_statement" and node.named_children:
        value, kind = unwrapped(node.named_children[0]), function.child_by_field_name("return_type")
        of = RETURNS.fullmatch(text(kind)) if kind is not None else None
        if value.type == "object" and of:
            yield of[1], value


def _variable(function, node):
    """
    Read a variable that may hold a state.

    Parameters
    ----------
    function : str
        The full name of the function that makes it.
    node : tree_sitter.Node
        A part of a declaration.

    Returns
    -------
    list of tuple
        One or none: the function, the variable's name, the name of what sets it or None, its type as `rules.states.parts` gives
        it, and what it starts as. For ``useState`` and for ``let``.
    """
    pattern, value = node.child_by_field_name("name"), unwrapped(node.child_by_field_name("value"))
    if pattern.type == "array_pattern" and value is not None and value.type == "call_expression":
        names = pattern.named_children
        if chain(value)[-1] != "useState" or [name.type for name in names] != ["identifier", "identifier"]:
            return []
        stated, start = value.child_by_field_name("type_arguments"), given(value)
        state = named(start[0]) if start else None
        of = parts(stated.named_children[0]) if stated is not None else state and TEXT
        return [(function, names[0], names[1], of, state)] if of else []
    kind = node.child_by_field_name("type")
    if pattern.type != "identifier" or kind is None or text(node.parent.children[0]) != "let":
        return []
    of = parts(kind)
    return [(function, pattern, None, of, named(value) if value is not None else None)] if of else []


def _followed(seen, variables):
    """
    Follow each variable through its file.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.
    variables : list of tuple
        As `_variable` gives them.

    Yields
    ------
    facts.seen.Clue
        One for each: ``uses`` has the function, the name and whether it is set, for each use. The name is None for something
        that isn't a fixed name. The lines are the variable's own, and then one for each use.
    """
    found = [([], []) for _ in variables]
    names = {}
    for at, (_, name, setter, _, _) in enumerate(variables):
        names.setdefault(text(name), []).append((at, name, False))
        if setter is not None:
            names.setdefault(text(setter), []).append((at, setter, True))

    def note(node, function, state, sets, calls):
        """
        Note a use of a variable.

        Parameters
        ----------
        node : tree_sitter.Node
            The variable's name, or that of what sets it.
        function : str
            The function it is in.
        state : str or None
            The name it is set to or compared with.
        sets : bool
            Whether it is set.
        calls : bool
            Whether `node` is what sets it.
        """
        for at, name, setter in names.get(text(node), ()) if node.type == "identifier" else ():
            if setter == calls and seen.variables.same(node, name):
                found[at][0].append([function, state, sets])
                found[at][1].append(node.start_point.row + 1)

    for function, node in seen.functions:
        for value, other, sets in uses(node):
            state = named(other)
            if sets or state:
                note(unwrapped(value), function, state, sets, False)
        for _, call in seen.calls.get(function, ()):
            called, handed = call.child_by_field_name("function"), given(call)
            if called is not None and len(handed) == 1:
                note(called, function, named(handed[0]), True, True)
    for (function, name, setter, of, start), (used, lines) in zip(variables, found, strict=True):
        data = {"name": text(name), "how": "let" if setter is None else "useState", "type": of, "start": start, "uses": used}
        yield Clue(function, None, data, [name.start_point.row + 1, *lines])


def _flags(group, names):
    """
    Find the flags of a component or a class that belong together.

    Parameters
    ----------
    group : rules.flags.Group
        Its flags.
    names : dict of int to str
        The full name of each function, by its node's id.

    Yields
    ------
    facts.seen.Clue
        One for each set of flags that are set in one place or read by one condition: the flags, the function and the values of
        each place, and how many conditions read them. The lines are the owner's, and then one for each place.
    """
    together = {flag: {flag} for flag in group.flags}
    for flags in [*(site.values for site in group.sites), *(read for read, _ in group.reads)]:
        joined = set().union(*(together[flag] for flag in flags))
        together.update(dict.fromkeys(joined, joined))
    done = set()
    for flag in group.flags:
        flags = [one for one in group.flags if one in together[flag]]
        if len(flags) < 2 or flag in done:
            continue
        done.update(flags)
        sites = [site for site in group.sites if not together[flag].isdisjoint(site.values)]
        owner = names.get(group.owner.id)
        data = {
            "owner": owner or text(group.owner.child_by_field_name("name") or group.owner)[:40],
            "flags": flags,
            "sites": [[names[site.around.id], site.values] for site in sites],
            "reads": sum(not together[flag].isdisjoint(read) for read, _ in group.reads),
        }
        lines = [min(site.lines.values()) for site in sites]
        yield Clue(owner or "<file>", None, data, [group.owner.start_point.row + 1, *lines])
