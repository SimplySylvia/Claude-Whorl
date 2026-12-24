"""What the rules about promises have in common: which lists are short, and what runs one at a time by itself."""

import re

from ..facts.syntax import text, unwrapped

PARTS = re.compile(r"batch|chunk|page|slice|splice|part", re.I)
"""Names of a group of items, which somebody has already made small."""

ONE_LINE = re.compile(r"^(tx|trx|transaction|redis|redisClient)$|redis$", re.I)
"""Names of what sends everything over one connection, so that asking at once is no burden."""


def is_short(over):
    """
    Tell whether a list has a few items at most, by how it is written.

    Parameters
    ----------
    over : tree_sitter.Node
        The list.

    Returns
    -------
    bool
        True for ``["day", "week"]``, ``KINDS`` and ``chunk(rows, 50)``.
    """
    over = unwrapped(over)
    if over.type == "array":
        return not any(part.type == "spread_element" for part in over.named_children)
    return (over.type == "identifier" and text(over).isupper()) or PARTS.search(text(over)) is not None


def shares_a_line(names):
    """
    Tell whether a call goes over a connection that takes one thing at a time.

    Parameters
    ----------
    names : list of str
        The names that lead to it, from `slow.chain`.

    Returns
    -------
    bool
        True for ``tx.user.create``: a transaction runs its queries one after the other.
    """
    return any(ONE_LINE.search(name) for name in names[:-1])
