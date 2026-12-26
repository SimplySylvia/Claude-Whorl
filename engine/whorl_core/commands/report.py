"""Wording that several commands share: what is wrong with a map, what it holds, and how a count or a problem is said."""

import sys

MAX_SHOWN = 20

SAID = {"high": "High", "med": "Medium", "low": "Low", "info": "Info"}
"""How a severity is written."""


def report_first(checked):
    """
    Print what is wrong with the first broken file.

    Parameters
    ----------
    checked : list of tuple of (str, list of str)
        As `mapfile.load.load` returns it.

    Returns
    -------
    bool
        Whether a file was broken.
    """
    for name, problems in checked:
        if problems:
            print(f"✗ {name}: {count(len(problems), 'problem')}", file=sys.stderr)
            for line in problems[:MAX_SHOWN]:
                print(f"    {line}", file=sys.stderr)
            if len(problems) > MAX_SHOWN:
                print(f"    … {len(problems) - MAX_SHOWN} more", file=sys.stderr)
            return True
    return False


def summary(graph, findings):
    """
    Count what a map holds.

    Parameters
    ----------
    graph : dict
        The parsed graph.json.
    findings : dict
        The parsed findings.json.

    Returns
    -------
    str
        For example ``22 pictures, 144 boxes, 19 findings``.
    """
    counts = (("picture", graph["graphs"]), ("box", graph["nodes"]), ("finding", findings["findings"]))
    return ", ".join(count(len(items), word) for word, items in counts)


def count(n, word):
    """
    Write a number with its word, in the plural when it needs one.

    Parameters
    ----------
    n : int
        How many.
    word : str
        The word for one of them.

    Returns
    -------
    str
        For example ``3 boxes``.
    """
    more = word[:-1] + "ies" if word.endswith("ry") else word + ("es" if word.endswith("x") else "s")
    return f"{n} {word if n == 1 else more}"


def tell(message):
    """
    Say something that isn't a command's result, so it goes to the error stream.

    Parameters
    ----------
    message : object
        The line, or the error that has it.
    """
    print(f"whorl: {message}", file=sys.stderr)
