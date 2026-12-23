"""Write the viewer and the map's data into .whorl/view/."""

import json
import shutil
from pathlib import Path

VIEWER = Path(__file__).resolve().parents[3] / "viewer" / "dist" / "index.html"

# What Whorl writes for itself. The rest of .whorl/ is the team's, to commit (PRD.md, "Files in the user's repo").
IGNORED = "graph.db\ngraph.json\nfindings.json\nview/\nhistory/\ndiagrams/\ningest.log\n"


def write_view(folder, graph, findings, at=None):
    """
    Write the page and its map.

    Parameters
    ----------
    folder : pathlib.Path
        The repo's ``.whorl`` folder. It is made when it isn't there.
    graph : dict
        The parsed graph.json.
    findings : dict
        The parsed findings.json.
    at : str, optional
        Id of the box, picture or finding the page starts at. By default, the top of the map.

    Returns
    -------
    pathlib.Path
        The page.

    Notes
    -----
    The data goes in a script that sets ``window.WHORL``, and not in a JSON file: a page opened from disk may not fetch
    the files beside it. A ``.gitignore`` that is already there is left as it is.
    """
    view = folder / "view"
    view.mkdir(parents=True, exist_ok=True)
    ignore = folder / ".gitignore"
    if not ignore.exists():
        ignore.write_text(IGNORED, encoding="utf-8")
    data = {"graph": graph, "findings": findings}
    if at:
        data["at"] = at
    (view / "data.js").write_text(f"window.WHORL={json.dumps(data, separators=(',', ':'))};\n", encoding="utf-8")
    page = view / "index.html"
    shutil.copyfile(VIEWER, page)
    return page
