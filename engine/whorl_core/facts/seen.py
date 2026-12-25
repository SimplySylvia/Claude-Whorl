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
        Which variable a name stands for, and what the file does to it.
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
