"""What a rule is, and what it says when it fires."""

from collections.abc import Callable
from typing import NamedTuple


class Hit(NamedTuple):
    """
    One place where a rule fires.

    Attributes
    ----------
    picture : dict
        The picture of the loop or the function it is about, from `layout.loop.draw_loop` or `layout.function.draw_function`,
        or one of those that show several files.
    path : list of tuple of (str, str)
        The boxes that show the problem, in order, each with what happens there.
    why : list of str
        The facts that matched.
    marks : list of dict
        The lines to mark in the code, as findings.json holds them without ``file``. At least one is a ``cause``.
    confidence : str
        ``low``, ``med`` or ``high``.
    code : str
        A hash of the code it is about, for a hit on a small part of a function. The finding is then the same one until that
        part changes. By default, it is until the loop or the function does.
    code_in : dict or None
        For a hit on a picture that shows no code: the picture of the function where the code is. The path can go over both.
    """

    picture: dict
    path: list
    why: list
    marks: list
    confidence: str = "high"
    code: str = ""
    code_in: dict | None = None


class Rule(NamedTuple):
    """
    One rule of the catalog in PRD.md.

    Attributes
    ----------
    id : str
        ``WH`` and three digits.
    title : str
        What it finds, in a few words.
    base : str
        How bad that is when it is certain and in code that runs: ``info``, ``low``, ``med`` or ``high``.
    limits : tuple of str
        Why a hit might be wrong.
    hits : collections.abc.Callable
        Takes the store and gives each `Hit`, always in the same order.
    on : bool
        Whether it runs in a repo that says nothing about it.
    look : collections.abc.Callable or None
        For a rule that has to know something the map doesn't hold. It gets each file as `facts.seen.Seen` while it is read, and
        yields a `facts.seen.Clue` for what it sees. ``hits`` gets them back from `clues.clues`.
    look_python : collections.abc.Callable or None
        The same for a Python file. Without it, a rule that has a ``look`` says nothing about Python.
    """

    id: str
    title: str
    base: str
    limits: tuple
    hits: Callable
    on: bool = True
    look: Callable | None = None
    look_python: Callable | None = None
