"""What a rule gets to look at while a file is read, and how it says what it saw."""

from typing import NamedTuple


class Seen(NamedTuple):
    """
    One file, taken apart.

    Attributes
    ----------
    root : tree_sitter.Node
        The top of the file.
    functions : list of tuple of (str, tree_sitter.Node)
        Every function by its full name, in code order. ``<file>``, the code outside all of them, comes first.
    loops : list of tuple of (str, int, tree_sitter.Node)
        Every loop: the function it is in, its number there, and its code.
    calls : dict of str to list of tuple of (int, tree_sitter.Node)
        The calls of each function, with their numbers. A function without calls isn't there.
    variables : variables.Variables
        Which variable a name stands for, and what the file does to it. None for a Python file.
    """

    root: object
    functions: list
    loops: list
    calls: dict
    variables: object


class Clue(NamedTuple):
    """
    Something a rule saw in the code that the map doesn't hold.

    Attributes
    ----------
    function : str
        The full name of the function it is in.
    loop : int or None
        The number of the loop it is about, in that function.
    data : dict
        What it saw, as plain values. No line numbers: those change when the code only moves.
    lines : list of int
        The lines it is about.
    names : list of dict
        What should be followed to where it leads: ``name``, a name in the function's code, with ``from`` for one that is only
        passed on from another module. ``here``, the full name of something in this file.
    """

    function: str
    loop: int | None
    data: dict
    lines: list = []
    names: list = []


def look_with(looks, seen):
    """
    Let the rules look at a file.

    Parameters
    ----------
    looks : dict of str to collections.abc.Callable
        What each does with it, by the rule's id.
    seen : Seen
        The file.

    Returns
    -------
    clues : list of dict
        What each saw: ``rule``, ``function``, ``loop``, ``data`` and ``names``.
    lines : list of list of int
        The lines each is about.
    """
    clues, lines = [], []
    for rule, look in looks.items():
        for clue in look(seen):
            clues.append({"rule": rule, "function": clue.function, "loop": clue.loop, "data": clue.data, "names": clue.names})
            lines.append(list(clue.lines))
    return clues, lines
