"""Read a map from a folder, checked, and describe it in a line."""

import json
import sys
from pathlib import Path

from .check import check_findings, check_graph

MAX_SHOWN = 20


def load(folder):
    """
    Read a map and check it.

    Parameters
    ----------
    folder : str or pathlib.Path
        Where graph.json and findings.json are.

    Returns
    -------
    graph : dict or None
        The parsed graph.json, or None when it can't be read.
    findings : dict or None
        The parsed findings.json, or None when it can't be read or the graph is broken.
    checked : list of tuple of (str, list of str)
        The name of each file that was read, and what is wrong with it. An empty list means it is good.
    """
    folder, findings = Path(folder), None
    graph, broken = _read(folder / "graph.json")
    checked = [("graph.json", [f"graph.json: {broken}"] if broken else check_graph(graph))]
    if not checked[0][1]:
        findings, broken = _read(folder / "findings.json")
        checked.append(("findings.json", [f"findings.json: {broken}"] if broken else check_findings(findings, graph)))
    return graph, findings, checked


def _read(path):
    """
    Read one JSON file.

    Parameters
    ----------
    path : pathlib.Path
        The file.

    Returns
    -------
    value : object
        What the file holds, or None.
    broken : str or None
        Why it couldn't be read, to follow the file's name in a sentence.
    """
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except FileNotFoundError:
        return None, "is missing"
    except (OSError, UnicodeDecodeError) as e:
        return None, f"can't be read: {e}"
    except json.JSONDecodeError as e:
        return None, f"isn't JSON: {e.msg} at line {e.lineno}, column {e.colno}"


def report_first(checked):
    """
    Print what is wrong with the first broken file.

    Parameters
    ----------
    checked : list of tuple of (str, list of str)
        As `load` returns it.

    Returns
    -------
    bool
        Whether a file was broken.
    """
    for name, problems in checked:
        if problems:
            print(f"✗ {name}: {_count(len(problems), 'problem')}", file=sys.stderr)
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
    return ", ".join(_count(len(items), word) for word, items in counts)


def _count(n, word):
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
    return f"{n} {word if n == 1 else word + ('es' if word.endswith('x') else 's')}"
