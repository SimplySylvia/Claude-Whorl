"""Note the values in one file that may act as a state, and what the file does with each."""

import re

from ..facts.seen import Clue
from ..facts.syntax import given, text, unwrapped
from ..facts.variables import FUNCTIONS
from ..rules.flags import groups
from ..rules.slow import chain
from ..rules.states import TEXT, kind_of, named, parts, uses
from .before import NOTHING, Before, Value, before
from .steps import look_at_steps
from .stored import stored, unseen
from .vendors import look_at_vendors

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
        One for each status in a new object of a known type: ``of``, ``field`` and ``state``. One for each place that sets or
        compares a field of a known type, which also has ``how``, and ``only`` and ``never`` as `before.Before` has them. One for
        each status in the database that a call sets: the same, with its ``table``, and ``picks`` when the query has a condition
        for it. One for each call that may set one without naming it: its ``table``, and ``unseen``, as `stored.unseen` has them.
        One for each state variable: its ``name``, its type, and what each use of it does. One for each variable that says what the
        next turn of a loop does, in the same form. One for each group of ``flags``. And one for each
        place that asks for a state of a ``vendor``.
    """
    variables, nodes = [], dict(seen.functions)
    for function, node in seen.functions:
        yield from _of_types(seen, function, node)
        for part in _inside(node):
            if part.type == "variable_declarator":
                variables += _variable(function, part)
            for owner, made in _objects(node, part):
                for pair in made.named_children:
                    state = named(pair.child_by_field_name("value")) if pair.type == "pair" else None
                    if state:
                        data = {"of": owner, "field": text(pair.child_by_field_name("key")), "state": state}
                        yield Clue(function, None, data, [pair.start_point.row + 1])
    for function, calls in seen.calls.items():
        for _, call in calls:
            for table, field, state, makes, known, picks in stored(call, nodes[function]):
                data = {"table": table, "field": field, "state": state, "how": "makes" if makes else "sets", **_plain(known)}
                data |= {"picks": True} if picks else {}
                yield Clue(function, None, data, [call.start_point.row + 1])
            for table, field in unseen(call):
                yield Clue(function, None, {"table": table, "unseen": field}, [call.start_point.row + 1])
    if variables:
        yield from _followed(seen, variables)
    yield from look_at_steps(seen, _plain)
    yield from look_at_vendors(seen)
    names = {node.id: name for name, node in seen.functions}
    for group in groups(seen):
        yield from _flags(group, names)


def _plain(known):
    """
    Write down what is known of a value before it is set.

    Parameters
    ----------
    known : before.Before
        What is known.

    Returns
    -------
    dict of str to list of str
        ``only`` and ``never``, each in order. One that says nothing isn't there.
    """
    only = {} if known.only is None else {"only": sorted(known.only)}
    return only | ({"never": sorted(known.never)} if known.never else {})


def _of_types(seen, function, node):
    """
    Find what a function does with the fields of known types.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.
    function : str
        The function's full name.
    node : tree_sitter.Node
        Its code.

    Yields
    ------
    facts.seen.Clue
        One for each place that sets a field, or compares it with a name.
    """
    for value, other, sets in uses(node):
        value, state = unwrapped(value), named(other)
        kind, field = kind_of(value, seen.variables) if sets or state else (None, None)
        if not kind or not field or len(kind) != 1:
            continue
        words = text(value).replace("?", "")
        same = Value(lambda part, words=words: text(part).replace("?", "") == words, lasts=True)
        known = before(value.parent, node, same) if sets else None
        data = {"of": kind[0], "field": field, "state": state, "how": "sets" if sets else "compares", **(_plain(known) if sets else {})}
        yield Clue(function, None, data, [other.start_point.row + 1])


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
        One for each: ``uses`` has the function, the name, whether it is set, and what is known of it before, for each use.
        ``handed`` says that what sets it goes to other code, which can set it to anything. The name is None for something
        that isn't a fixed name. The lines are the variable's own, and then one for each use.
    """
    found = [([], []) for _ in variables]
    names, nodes = {}, dict(seen.functions)
    for at, (_, name, setter, _, _) in enumerate(variables):
        names.setdefault(text(name), []).append((at, name, False))
        if setter is not None:
            names.setdefault(text(setter), []).append((at, setter, True))

    def follow(at):
        """
        Say how a variable is found in the code.

        Parameters
        ----------
        at : int
            Its number.

        Returns
        -------
        before.Value
            The variable.
        """
        name, setter = text(variables[at][1]), variables[at][2]

        def after(call):
            """
            Read a call of what sets the variable.

            Parameters
            ----------
            call : tree_sitter.Node
                The call.

            Returns
            -------
            before.Before or None
                What it is then.
            """
            called, handed = call.child_by_field_name("function"), given(call)
            if setter is None or called is None or text(called) != text(setter):
                return None
            state = named(handed[0]) if len(handed) == 1 else None
            return Before(frozenset([state])) if state else NOTHING

        return Value(lambda part: part.type == "identifier" and text(part) == name, after)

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
                known = _plain(before(node.parent, nodes[function], follow(at))) if sets else {}
                found[at][0].append([function, state, sets, known])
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
    handed = _handed(seen, [setter for _, _, setter, _, _ in variables if setter is not None])
    for (function, name, setter, of, start), (used, lines) in zip(variables, found, strict=True):
        data = {"name": text(name), "how": "let" if setter is None else "useState", "type": of, "start": start, "uses": used}
        data |= {"handed": True} if setter is not None and setter.id in handed else {}
        yield Clue(function, None, data, [name.start_point.row + 1, *lines])


def _handed(seen, setters):
    """
    Find what sets a variable and is handed to other code, as in ``<Tabs onChange={setTab} />``.

    Parameters
    ----------
    seen : facts.seen.Seen
        The file.
    setters : list of tree_sitter.Node
        The names of what sets each variable, where they are made.

    Returns
    -------
    set of int
        The ids of those that are.
    """
    names, found = {}, set()
    for setter in setters:
        names.setdefault(text(setter), []).append(setter)
    waiting = [seen.root] if names else []
    while waiting:
        node = waiting.pop()
        waiting.extend(node.named_children)
        if node.type not in ("identifier", "shorthand_property_identifier") or text(node) not in names:
            continue
        if node.parent.type != "array_pattern" and node.parent.child_by_field_name("function") != node:
            found.update(setter.id for setter in names[text(node)] if seen.variables.same(node, setter))
    return found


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
        each place, how many conditions read several of them, and how many read one. The lines are the owner's, and then one for each place.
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
            "asks": sum(one in together[flag] for one, _ in group.asks),
        }
        lines = [min(site.lines.values()) for site in sites]
        yield Clue(owner or "<file>", None, data, [group.owner.start_point.row + 1, *lines])
