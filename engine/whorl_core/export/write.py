"""Write a map to files, for the page and for other programs."""

import json
import os

from ..own_folder import make_own_folder


def write_map(folder, graph, findings):
    """
    Write graph.json and findings.json.

    Parameters
    ----------
    folder : pathlib.Path
        The repo's ``.whorl`` folder. It is made when it isn't there.
    graph : dict
        What graph.json holds, from `graph.build_graph`.
    findings : dict
        What findings.json holds, from `rules.run.check`.
    """
    make_own_folder(folder)
    for name, value in (("graph.json", graph), ("findings.json", findings)):
        # A page or another command may be reading the old one, so the new one takes its place only once it is whole.
        half = folder / f"{name}.{os.getpid()}"
        half.write_text(json.dumps(value, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
        half.replace(folder / name)
