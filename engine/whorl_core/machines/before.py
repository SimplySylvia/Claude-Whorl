"""Work out what a value can be where the code sets it, from the conditions on the way there."""

from typing import NamedTuple

from ..facts.syntax import given, text, unwrapped
from ..facts.variables import FUNCTIONS
from ..rules.states import COMPARES, named

LOOPS = ("for_statement", "for_in_statement", "while_statement", "do_statement")
"""Code that runs again. What an earlier turn did isn't known."""

LEAVES = ("return_statement", "throw_statement", "break_statement", "continue_statement")
"""Code after which the rest of a block doesn't run."""


class Before(NamedTuple):
    """
    What is known of a value at one place.

    Attributes
    ----------
    only : frozenset of str or None
        The names that it can have, as `rules.states.named` gives them. None when nothing says so.
    never : frozenset of str
        The names that it can't have.
    """

    only: frozenset = None
    never: frozenset = frozenset()

    def both(self, other):
        """
        Put together two things that are true at once.

        Parameters
        ----------
        other : Before
            The other.

        Returns
        -------
        Before
            What follows from both.
        """
        only = self.only if other.only is None else other.only if self.only is None else self.only & other.only
        return Before(only, self.never | other.never)


NOTHING = Before()
"""When nothing is known."""


class Value(NamedTuple):
    """
    The value that is followed.

    Attributes
    ----------
    is_it : collections.abc.Callable
        Told a part of the code, says whether it is the value.
    after : collections.abc.Callable, optional
        Told a call, gives what is known of the value after it. None for a call that doesn't set it.
    lasts : bool, optional
        Whether what a function knows still holds in a function that it hands to a call, such as ``db.transaction(async () => …)``.
        It doesn't for a React state, which may have changed when a click runs the inner one.
    """

    is_it: object
    after: object = lambda call: None
    lasts: bool = False


def fixed(value):
    """
    Read a value that is always the same.

    Parameters
    ----------
    value : tree_sitter.Node
        The value.

    Returns
    -------
    str or None
        As `rules.states.named` gives a name. A whole number is one too, in quotes: ``"1"``.
    """
    number = unwrapped(value)
    return f'"{text(number)}"' if number.type == "number" and text(number).isdigit() else named(value)


def before(place, function, value):
    """
    Find what a value can be at a place.

    Parameters
    ----------
    place : tree_sitter.Node
        Code in the function, such as what sets the value.
    function : tree_sitter.Node
        The function.
    value : Value
        The value.

    Returns
    -------
    Before
        What the function says about it on the way there. A set of the value that comes first says it all, and one that may or
        may not have run ends what is known.
    """
    known, node = NOTHING, place
    while (node != function or value.lasts) and node.parent is not None:
        around = node.parent
        known = known.both(_from_condition(node, around, value))
        for sibling in _earlier(node, around):
            sets = _sets(sibling, value)
            if sets:
                return known.both(sets[0]) if _is_plain(sibling) else known
            if sibling.type == "if_statement" and sibling.child_by_field_name("alternative") is None and _ends(sibling):
                known = known.both(_when(sibling.child_by_field_name("condition"), False, value))
        if around.type in LOOPS or (around.type in FUNCTIONS and not (value.lasts and around.parent.type == "arguments")):
            return known
        if tried := _tried(node, around, value):
            tried.append(before(around, function, value))
            sure = all(one.only is not None for one in tried)
            return known.both(Before(frozenset().union(*(one.only for one in tried)))) if sure else known
        node = around
    return known


def _from_condition(node, around, value):
    """
    Read the condition that leads from one part of the code to a part of it.

    Parameters
    ----------
    node : tree_sitter.Node
        The part.
    around : tree_sitter.Node
        What it is in.
    value : Value
        The value.

    Returns
    -------
    Before
        What the condition says when `node` runs.
    """
    if around.type in ("if_statement", "ternary_expression", "while_statement"):
        for part, holds in (("consequence", True), ("body", True), ("alternative", False)):
            if around.child_by_field_name(part) == node:
                return _when(around.child_by_field_name("condition"), holds, value)
    elif around.type == "binary_expression" and around.child_by_field_name("right") == node:
        sign = text(around.child_by_field_name("operator"))
        if sign in ("&&", "||"):
            return _when(around.child_by_field_name("left"), sign == "&&", value)
    elif around.type in ("switch_case", "switch_default") and value.is_it(unwrapped(around.parent.parent.child_by_field_name("value"))):
        return _case(node, around)
    return NOTHING


def _case(node, around):
    """
    Read which case of a ``switch`` leads to some code.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.
    around : tree_sitter.Node
        The case it is in.

    Returns
    -------
    Before
        The names of the case, and of those above it that go on into it. For ``default``, what it isn't.
    """
    cases = [part for part in around.parent.named_children if part.type == "switch_case"]
    if around.type == "switch_default":
        return Before(None, frozenset(name for part in cases if (name := fixed(part.child_by_field_name("value")))))
    if around.child_by_field_name("value") == node:
        return NOTHING
    at = cases.index(around)
    names = [fixed(around.child_by_field_name("value"))]
    while at and not _ends(cases[at - 1]):
        at -= 1
        names.append(fixed(cases[at].child_by_field_name("value")))
    return NOTHING if None in names else Before(frozenset(names))


def _earlier(node, around):
    """
    List the statements that run before one, the nearest first.

    Parameters
    ----------
    node : tree_sitter.Node
        The statement.
    around : tree_sitter.Node
        What it is in.

    Returns
    -------
    list of tree_sitter.Node
        The statements. Empty for code that isn't in a block.
    """
    if around.type not in ("statement_block", "program", "switch_case", "switch_default"):
        return []
    parts = around.named_children
    return [part for part in reversed(parts[: parts.index(node)]) if part != around.child_by_field_name("value")]


def _sets(node, value):
    """
    Find where some code sets the value.

    Parameters
    ----------
    node : tree_sitter.Node
        The code.
    value : Value
        The value.

    Returns
    -------
    list of Before
        What the value is after each. Nothing is known after a set to something that isn't a name.
    """
    found, waiting = [], [node]
    while waiting:
        part = waiting.pop()
        if part.type == "assignment_expression" and value.is_it(unwrapped(part.child_by_field_name("left"))):
            name = fixed(part.child_by_field_name("right"))
            found.append(Before(frozenset([name])) if name else NOTHING)
        elif part.type == "call_expression" and (known := value.after(part)) is not None:
            found.append(known)
        if part == node or part.type not in FUNCTIONS:
            waiting.extend(reversed(part.named_children))
    return found


def _is_plain(statement):
    """
    Tell whether a statement always does what is in it.

    Parameters
    ----------
    statement : tree_sitter.Node
        The statement.

    Returns
    -------
    bool
        False for one with branches or loops.
    """
    first = statement.named_children[0] if statement.named_children else statement
    if statement.type == "lexical_declaration" and len(statement.named_children) == 1:
        first = first.child_by_field_name("value") or first
    elif statement.type != "expression_statement":
        return False
    return first.type in ("assignment_expression", "call_expression", "await_expression")


def _ends(statement):
    """
    Tell whether nothing after a branch runs when the branch does.

    Parameters
    ----------
    statement : tree_sitter.Node
        An ``if`` or a case of a ``switch``.

    Returns
    -------
    bool
        Whether its last part leaves.
    """
    last = statement.child_by_field_name("consequence") if statement.type == "if_statement" else statement
    while last.type in ("statement_block", "switch_case", "switch_default"):
        parts = [part for part in last.named_children if part.type != "comment" and part != last.child_by_field_name("value")]
        if not parts:
            return False
        last = parts[-1]
    return last.type in LEAVES


def _tried(node, around, value):
    """
    Find what a ``try`` may have done to the value when its ``catch`` or ``finally`` runs.

    Parameters
    ----------
    node : tree_sitter.Node
        A part of the ``try``.
    around : tree_sitter.Node
        What it is in.
    value : Value
        The value.

    Returns
    -------
    list of Before
        What the value is after each set in it. A set at the very end is none for a ``catch``: when that ran, nothing was left to
        fail.
    """
    if around.type != "try_statement" or around.child_by_field_name("body") == node:
        return []
    parts = [part for part in around.child_by_field_name("body").named_children if part.type != "comment"]
    return [known for part in (parts[:-1] if node.type == "catch_clause" else parts) for known in _sets(part, value)]


def _when(condition, holds, value):
    """
    Read what a condition says about the value.

    Parameters
    ----------
    condition : tree_sitter.Node
        The condition.
    holds : bool
        Whether it is true or false.
    value : Value
        The value.

    Returns
    -------
    Before
        What follows. Nothing for a condition about something else.
    """
    condition = unwrapped(condition)
    while condition.type == "parenthesized_expression":
        condition = unwrapped(condition.named_children[0])
    if condition.type == "unary_expression" and text(condition.child_by_field_name("operator")) == "!":
        return _when(condition.child_by_field_name("argument"), not holds, value)
    names, same = None, holds
    if condition.type == "binary_expression":
        sign, left, right = (condition.child_by_field_name(part) for part in ("operator", "left", "right"))
        sign = text(sign)
        if sign in ("&&", "||"):
            one, other = _when(left, holds, value), _when(right, holds, value)
            if (sign == "&&") == holds:
                return one.both(other)
            return Before(one.only | other.only) if one.only is not None and other.only is not None else NOTHING
        if sign in COMPARES:
            other = right if value.is_it(unwrapped(left)) else left if value.is_it(unwrapped(right)) else None
            names, same = other is not None and [fixed(other)], holds == (sign[0] == "=")
    elif condition.type == "call_expression" and text(condition.child_by_field_name("function")).endswith(".includes"):
        listed, asked = unwrapped(condition.child_by_field_name("function").child_by_field_name("object")), given(condition)
        if listed.type == "array" and len(asked) == 1 and value.is_it(unwrapped(asked[0])):
            names = [fixed(part) for part in listed.named_children if part.type != "comment"]
    if not names or None in names:
        return NOTHING
    return Before(frozenset(names)) if same else Before(None, frozenset(names))
