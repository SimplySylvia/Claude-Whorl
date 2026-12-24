"""What the rules about React effects have in common: the parts of a ``useEffect``."""

import re
from typing import NamedTuple

from ..facts.variables import FUNCTIONS
from .slow import chain

EFFECTS = re.compile(r"^use(Isomorphic)?(Layout|Insertion)?Effect$")
"""Names of what runs code after a component is drawn."""


class Effect(NamedTuple):
    """
    One effect.

    Attributes
    ----------
    run : tree_sitter.Node
        The function that it runs.
    waits_on : tree_sitter.Node or None
        The list of values that make it run again. None when there is no list, and then it runs after every draw.
    """

    run: object
    waits_on: object


def effect_of(call):
    """
    Read a call as an effect.

    Parameters
    ----------
    call : tree_sitter.Node
        The call.

    Returns
    -------
    Effect or None
        None when it isn't one, or is handed a function by name.
    """
    given = call.child_by_field_name("arguments")
    if given is None or not EFFECTS.match(chain(call)[-1]):
        return None
    given = [part for part in given.named_children if part.type != "comment"]
    if not given or given[0].type not in ("arrow_function", "function_expression"):
        return None
    return Effect(given[0], given[1] if len(given) > 1 else None)


def own_parts(function, kinds):
    """
    Find the nodes of some kinds in a function, leaving out the functions inside it.

    Parameters
    ----------
    function : tree_sitter.Node
        The function.
    kinds : set of str
        The kinds.

    Returns
    -------
    list of tree_sitter.Node
        In the order of the code.
    """
    found, waiting = [], [function.child_by_field_name("body")]
    while waiting:
        node = waiting.pop()
        if node.type in kinds:
            found.append(node)
        if node.type not in FUNCTIONS:
            waiting.extend(reversed(node.named_children))
    return found
