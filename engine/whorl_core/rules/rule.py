"""What a rule is, and what it says when it fires."""

from collections.abc import Callable
from typing import NamedTuple


class Hit(NamedTuple):
    """
    One place where a rule fires.

    Attributes
    ----------
    loop : str
        The id of the loop it is about.
    picture : dict
        The loop's picture, from `layout.loop.draw_loop`.
    path : list of tuple of (str, str)
        The boxes that show the problem, in order, each with what happens there.
    why : list of str
        The facts that matched.
    marks : list of dict
        The lines to mark in the code, as findings.json holds them without ``file``. At least one is a ``cause``.
    confidence : str
        ``low``, ``med`` or ``high``.
    """

    loop: str
    picture: dict
    path: list
    why: list
    marks: list
    confidence: str = "high"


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
    """

    id: str
    title: str
    base: str
    limits: tuple
    hits: Callable
    on: bool = True
