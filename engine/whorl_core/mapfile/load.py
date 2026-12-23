"""Read a map from a folder, checked."""

import json
from pathlib import Path

from .check import check_findings, check_graph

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
