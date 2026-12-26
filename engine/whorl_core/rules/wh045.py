"""WH045: a setting that the code reads, and that nothing gives to the part that runs it."""

import re
from difflib import get_close_matches

from ..entries.find import TESTS
from ..platform.facts import get, line_at
from ..source.files import SYSTEM
from ..system.uses import settings_texts
from .boxes import call_box, function_picture
from .clues import clues
from .deployed import deployed, uses_of
from .env import look
from .rule import Hit, Rule

GIVEN = re.compile(
    r"NODE_\w+|NEXT_\w+|VITE_\w+|REACT_APP_\w+|EXPO_\w+|PORT|HOST|HOSTNAME|HOME|PATH|PWD|USER|SHELL|TZ|LANG|TMPDIR|TEMP"
    r"|CI|DEBUG|TEST|LOG_LEVEL|(npm|AWS|LAMBDA|ECS|K|CLOUD_RUN|FUNCTION|GOOGLE|GCP|GCLOUD|GAE|KUBERNETES|VERCEL|NETLIFY|GITHUB|CF"
    r"|FLY|RENDER|RAILWAY|HEROKU|JEST|VITEST|PLAYWRIGHT)_\w+"
)
"""Settings that the system, the cloud or the build gives, or that only matter while the app is built or tested."""

TOOL = re.compile(r"(^|/)(?!next\.)[\w.-]+\.config\.\w+$")
"""Files that set up a tool, such as ``playwright.config.ts``. The app itself doesn't run them."""

IMAGE = re.compile(r"^\s*(?:ENV|ARG)\s+(.+(?:\\\n.*)*)", re.MULTILINE | re.IGNORECASE)
"""The lines of a Dockerfile that give settings."""

LISTS = (
    "container_definitions", "template.0.containers", "template.0.template.0.containers", "service_config", "environment_variables",
    "source_configuration", "environment", "spec.template.spec.containers", "spec.containers",
)  # fmt: skip
"""Where each kind of part says what it is given. The first one it has is the line to look at."""

MOST = 0.5
"""How many of the settings that an app reads may be missing. With more, they come from somewhere else."""

ALIKE = 0.75
"""How much two names must look like each other, from 0 to 1, to say that one may stand for the other."""


def _hits(db):
    """
    Show each setting that is missing.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each app and setting, with the first place that reads it.
    """
    known = [(place, app, parts, names) for place in deployed(db) for app, parts, names in _told(place) if names]
    reads = [one for one in clues(db, "WH045") if not TESTS.search(one.file) and not TOOL.search(one.file)] if known else []
    if not reads:
        return
    uses = uses_of(db)
    given = _from_images(db) | {one.data["name"] for one in reads if one.data["use"] == "written"}
    for place, app, parts, names in known:
        nodes = uses[app].nodes if app in uses else set()
        read = {}
        for one in reads:
            if one.node in nodes and not GIVEN.fullmatch(one.data["name"]):
                read.setdefault(one.data["name"], []).append(one)
        missing = {name: own for name, own in read.items() if name not in names and name not in given}
        needed = {name: own for name, own in missing.items() if all(one.data["use"] != "optional" for one in own)}
        if len(needed) > MOST * len(read):
            continue
        for name, own in needed.items():
            alike = get_close_matches(name, sorted(names - read.keys()), 1, ALIKE)
            if alike or any(one.data["use"] == "needed" for one in own):
                yield _hit(db, place, app, parts[0], own, alike)


def _told(place):
    """
    List what each app is told by the files that deploy it.

    Parameters
    ----------
    place : deployed.Deployed
        The platform.

    Returns
    -------
    list of tuple of (str, list of platform.parts.Part, set of str)
        The app's folder, what runs it, and the names of its settings. An app isn't there when a part of them isn't known.
    """
    runners = {}
    for part in place.platform.parts:
        if part.address in place.runs:
            runners.setdefault(place.runs[part.address], []).append(part)
    return [
        (app, parts, {setting.name for part in parts for box in part.containers for setting in box.settings})
        for app, parts in sorted(runners.items())
        if all(part.containers and all(box.whole for box in part.containers) for part in parts)
    ]


def _from_images(db):
    """
    List the settings that a Dockerfile of the repo gives.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Returns
    -------
    set of str
        Their names.
    """
    texts = [
        text for path, text in settings_texts(db).items() if "Dockerfile" in path and SYSTEM.fullmatch(path.rpartition("/")[2])
    ]
    said = " ".join(line for text in texts for line in IMAGE.findall(text))
    return set(re.findall(r"\b([A-Za-z_]\w*)(?==|\s|$)", said))


def _list_of(part):
    """
    Find the line where the settings of a part are listed.

    Parameters
    ----------
    part : platform.parts.Part
        The part.

    Returns
    -------
    tuple of (str, int)
        The file and the line. Those of the part itself when it has no list.
    """
    config = part.task or part.config
    way = next((way for way in LISTS if get(config, way) is not None), None)
    return line_at(config, way) if way else (part.file, part.line)


def _hit(db, place, app, part, reads, alike):
    """
    Describe one setting.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    place : deployed.Deployed
        The platform.
    app : str
        The app's folder.
    part : platform.parts.Part
        What runs the app.
    reads : list of clues.Kept
        The places that read it.
    alike : list of str
        A setting that the part has and the app doesn't read, when its name is nearly the same.

    Returns
    -------
    rule.Hit
        What to report.
    """
    one = next((one for one in reads if one.data["use"] == "needed"), reads[0])
    [line], name, code = one.lines, one.data["name"], function_picture(db, one.node)
    file, at = _list_of(part)
    told = f"no file gives {name} to {part.name}"
    path = [
        (call_box(code, line)["id"], f"{place.names[app]} reads {name} ({one.file}:{line})"),
        (place.box(part), f"it runs on {part.name}, and {told} ({file}:{at})"),
    ]
    why = [
        f"{name} is undefined there, and the code counts on it."
        if one.data["use"] == "needed"
        else f"{name} is undefined there. The code hands it on and doesn't look whether it is there."
    ]
    if alike:
        why.append(f"{part.name} is given {alike[0]}, which {place.names[app]} doesn't read.")
    if len(reads) > 1:
        why.append(f"{len(reads)} places read {name}.")
    marks = [
        {"file": file, "line": at, "kind": "cause", "step": 2, "note": told},
        {"file": one.file, "line": line, "kind": "cause", "step": 1, "note": f"reads {name}"},
    ]
    picture = {**place.picture, "graph": {**place.picture["graph"], "file": file}}
    return Hit(picture, path, why, marks, "med", f"{app} {part.address} {name}", code)


RULE = Rule(
    "WH045",
    "Setting that the code reads and nothing sets",
    "med",
    (
        "Something outside these files may set it, such as a script that starts the app or a person in the cloud's own console.",
        "It may be meant to be missing, when it only turns something on.",
        "Another command of the same app may be the one that reads it.",
    ),
    _hits,
    look=look,
)
"""The rule."""
