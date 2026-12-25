"""Ask one rule what it sees in a piece of code."""

from whorl_core.facts import extract
from whorl_core.rules.registry import LOOKS


def saw(rule, code):
    """
    Let a rule look at some code.

    Parameters
    ----------
    rule : str
        The rule's id.
    code : str
        The code.

    Returns
    -------
    list of dict
        The data of each clue it gives.
    """
    return [clue["data"] for clue in extract(code.encode(), "tsx", {rule: LOOKS[rule]})["clues"]]
