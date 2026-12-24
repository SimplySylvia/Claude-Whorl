"""Write the viewer and the map's data into .whorl/view/."""

import json
import shutil
from pathlib import Path

from ..own_folder import make_own_folder

VIEWER = Path(__file__).resolve().parents[3] / "viewer" / "dist" / "index.html"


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
    the files beside it.
    """
    view = make_own_folder(folder) / "view"
    view.mkdir(exist_ok=True)
    data = {"graph": graph, "findings": findings}
    if at:
        data["at"] = at
    (view / "data.js").write_text(f"window.WHORL={json.dumps(data, separators=(',', ':'))};\n", encoding="utf-8")
    page = view / "index.html"
    shutil.copyfile(VIEWER, page)
    return page
