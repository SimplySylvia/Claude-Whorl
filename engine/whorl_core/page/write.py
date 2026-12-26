"""Write the viewer and the map's data into .whorl/view/, and tell a page that is already open what changed."""

import hashlib
import os
import shutil
from pathlib import Path

from ..own_folder import make_own_folder
from ..runtime.evidence import with_evidence
from ..runtime.measure import with_runtime
from .parts import compact, difference, hashes, pictures_of, rest_of
from .stops import last_stop, new_stop, parts, remember, stops

VIEWER = Path(__file__).resolve().parents[3] / "viewer" / "dist" / "index.html"


def write_view(folder, graph, findings, at=None, commit=None):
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
    commit : dict, optional
        The commit the map is of, from `source.commits.describe`.

    Returns
    -------
    pathlib.Path
        The page.

    Notes
    -----
    The data goes in scripts, and not in JSON files: a page opened from disk may not fetch the files beside it. ``data.js``
    has the whole map, for a page that is being opened. ``newest.js`` is tiny, and an open page reads it four times a second. When
    it names a later stop, the page reads ``changes/<number>.js`` for each stop it hasn't seen.
    """
    graph = with_evidence(with_runtime(folder, graph), findings)
    view = make_own_folder(folder) / "view"
    page, changes = view / "index.html", view / "changes"
    changes.mkdir(parents=True, exist_ok=True)
    pictures, commit_id = pictures_of(graph), commit and commit["id"]
    now = {"picture": hashes(pictures), "source": hashes(graph["sources"])}
    now["rest"] = hashes({"rest": [rest_of(graph), findings, commit_id]})
    about = {"viewer": hashlib.sha1(VIEWER.read_bytes()).hexdigest(), "app": graph["app"]["name"]}
    with stops(view) as db:
        stop, before = last_stop(db, about) if page.exists() else None, parts(db)
        if not stop:
            stop = new_stop()
            shutil.copyfile(VIEWER, page)
        elif before != now:
            stop = stop.next()
            change = {"findings": findings, "commit": commit, **difference(graph, pictures, before, now)}
            _write_script(changes / f"{stop.number}.js", f"WHORL_CHANGES[{stop.number}]", change)
        live = stop._asdict()
        _write_script(view / "newest.js", "WHORL_NEWEST", {**live, "commit": commit_id})  # hooks/post-commit.sh reads it too
        data = {"graph": graph, "findings": findings, "live": {**live, "commit": commit}}
        _write_script(view / "data.js", "WHORL", {**data, "at": at} if at else data)
        for old in changes.glob("*.js"):
            if not stop.first < int(old.stem) <= stop.number:
                old.unlink(missing_ok=True)
        remember(db, stop, about, commit_id, now)
    return page


def _write_script(path, name, value):
    """
    Write a script that sets one value on the page's window.

    Parameters
    ----------
    path : pathlib.Path
        The script.
    name : str
        The value's name there.
    value : object
        Anything JSON can hold.
    """
    # A page may be reading the old one, so the new one takes its place only once it is whole.
    half = path.with_suffix(f".{os.getpid()}")
    half.write_text(f"window.{name}={compact(value)};\n", encoding="utf-8")
    half.replace(path)
