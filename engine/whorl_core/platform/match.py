"""Find which app of the repo each part of a platform runs."""

import posixpath
import re
from typing import NamedTuple

from .facts import say
from .find import ENVIRONMENTS, platforms
from .images import sort_of_image
from .sorts import RUNS

USUAL_PORTS = {80, 443, 3000, 5000, 8000, 8080}
"""Ports that so many programs listen on that they say nothing."""

EMPTY_WORDS = {
    *ENVIRONMENTS,
    "the",
    "service",
    "svc",
    "container",
    "deployment",
    "ecs",
    "task",
    "function",
    "lambda",
    "image",
    "repo",
}
"""Words in a name that don't say which app it is."""

LISTENS = re.compile(r"^\s*EXPOSE\s+(\d+)", re.MULTILINE | re.IGNORECASE)
"""A port in a Dockerfile."""

SAID = "your team said so"
"""Why, when a person said it."""

SERVED = ("site", "bucket")
"""Sorts that can hold the files of a web page."""


class Match(NamedTuple):
    """
    An app and what runs it.

    Attributes
    ----------
    app : str
        The app's folder, as `system.apps.App` has it.
    how : str
        Why they belong together, in words.
    read : bool
        False when it isn't on the map, since there is no code in it that Whorl can read.
    """

    app: str
    how: str
    read: bool = True


class Placed(NamedTuple):
    """
    A platform and what each part of it runs.

    Attributes
    ----------
    platform : find.Platform
        The platform.
    matches : dict of str to Match
        The app of each part that is known, by the part's address.
    """

    platform: object
    matches: dict


def place_apps(texts, apps, title, said=None, beside=()):
    """
    Find what a repo is deployed on, and which app each part runs.

    Parameters
    ----------
    texts : dict of str to str
        What the settings files hold, by path.
    apps : list of system.apps.App
        The apps.
    title : str
        The repo's name.
    said : dict of str to (str or None), optional
        What people said, from `said.read_said`.
    beside : list of system.apps.App, optional
        Apps that aren't on the map, from `system.apps.apps_beside`. They only get the parts that no app on the map has.

    Returns
    -------
    list of Placed
        In the order of `find.platforms`.
    """
    found = platforms(texts)
    placed = []
    for one in found:
        matches = match(one, found, apps, texts, title, said)
        others = match(one, found, beside, texts, title, said) if beside else {}
        placed.append(Placed(one, {address: known._replace(read=False) for address, known in others.items()} | matches))
    return placed


def runs_on(placed):
    """
    Say where each app runs.

    Parameters
    ----------
    placed : list of Placed
        From `place_apps`.

    Returns
    -------
    dict of str to str
        In words, by the app's folder. The first platform that has it counts, since those in a cloud come first.
    """
    found = {}
    for platform, matches in placed:
        parts = {}
        for part in platform.parts:
            if part.address in matches:
                parts.setdefault(matches[part.address].app, []).append(part)
        for app, own in parts.items():
            what = "Docker Compose" if platform.by == "Docker Compose" else own[0].about
            found.setdefault(app, f"{what} · {', '.join(dict.fromkeys(part.name for part in own))} ({own[0].file})")
    return found


def match(platform, others, apps, texts, title, said=None):
    """
    Find which app each part runs.

    Parameters
    ----------
    platform : find.Platform
        The platform.
    others : list of find.Platform
        All platforms of the repo. One may say how an image is built that another one runs.
    apps : list of system.apps.App
        The apps.
    texts : dict of str to str
        What the settings files hold, by path. Dockerfiles are among them.
    title : str
        The repo's name.
    said : dict of str to (str or None), optional
        What people said, from `said.read_said`. It wins.

    Returns
    -------
    dict of str to Match
        By the address of the part. A part isn't in it when nothing says surely which app it runs.
    """
    said = said or {}
    own = [part for part in platform.parts if can_run_app(part) and said.get(part.name, "") is not None]
    names = _Names(apps, own, title)
    built = _built_images(others)
    found = {}
    for part in own:
        one = _said(part, said, apps) or _by_folder(part, built, apps, texts) or names.match(part)
        if one:
            found[part.address] = one
    _by_same_image(own, found)
    _by_port(own, found, apps, texts)
    left = [part for part in own if part.address not in found and part.sort in ("service", "function") and part.containers]
    if len(left) == 1 and not found and [app.folder for app in apps] == [""]:
        found[left[0].address] = Match("", "the only app and the only service")
    return found


def can_run_app(part):
    """
    Tell whether a part can run an app of the repo.

    Parameters
    ----------
    part : parts.Part
        The part.

    Returns
    -------
    bool
        Whether it runs code, holds web pages, or is made by something that isn't known. A machine says nothing of what is on it.
    """
    if part.sort in RUNS and part.sort != "machine":
        return not (part.containers and sort_of_image(say(part.containers[0].image)))
    return part.sort in SERVED or part.sort == "module"


def _said(part, said, apps):
    """
    Look a part up in what people said.

    Parameters
    ----------
    part : parts.Part
        The part.
    said : dict of str to (str or None)
        An app's folder by the name of a part.
    apps : list of system.apps.App
        The apps.

    Returns
    -------
    Match or None
        The match. None when nobody said anything, or that app is gone.
    """
    folder = said.get(part.name)
    return next((Match(app.folder, SAID) for app in apps if app.folder.strip("/") == folder), None)


def _image_name(part):
    """
    Take the last word of the image that a part runs.

    Parameters
    ----------
    part : parts.Part
        The part.

    Returns
    -------
    str
        ``api`` for ``ghcr.io/shop/api:1``. Empty when it isn't known.
    """
    image = say(part.containers[0].image) if part.containers else ""
    return re.sub(r"[:@].*$", "", image.rpartition("/")[2]).strip("….")


def _built_images(platforms):
    """
    List where images are built.

    Parameters
    ----------
    platforms : list of find.Platform
        All platforms of the repo.

    Returns
    -------
    dict of str to str
        The Dockerfile by the last word of the image. Without those that two places build.
    """
    found = {}
    for platform in platforms:
        for part in platform.parts:
            if part.containers and part.containers[0].built and (name := _image_name(part)):
                found.setdefault(name, set()).add(part.containers[0].built)
    return {name: next(iter(places)) for name, places in found.items() if len(places) == 1}


def _by_folder(part, built, apps, texts):
    """
    Match a part by where its code is built.

    Parameters
    ----------
    part : parts.Part
        The part.
    built : dict of str to str
        As `_built_images` gives it.
    apps : list of system.apps.App
        The apps.
    texts : dict of str to str
        What the settings files hold, by path.

    Returns
    -------
    Match or None
        The app whose folder has the Dockerfile, or the only one that the Dockerfile names.
    """
    if not part.containers:
        return None
    file = part.containers[0].built or built.get(_image_name(part), "")
    if not file and part.sort == "function":  # the archive or folder with its code
        image = say(part.containers[0].image)
        within = [app for app in apps if app.folder and re.search(rf"(^|/){re.escape(app.folder)}", image)]
        return Match(within[0].folder, f"its code comes from {image}") if len(within) == 1 else None
    around = [app for app in apps if app.folder and file.startswith(app.folder)]
    if around:
        return Match(max(around, key=lambda app: len(app.folder)).folder, f"built from {file}")
    named = [
        app
        for app in apps
        if app.folder and re.search(rf"(^|[\s/\"'=]){re.escape(app.folder.rstrip('/'))}(?=[/\s\"'\],]|$)", texts.get(file, ""))
    ]
    if len(named) == 1:
        return Match(named[0].folder, f"{file} names its folder")
    if file and [app.folder for app in apps] == [""] and "/" not in file:
        return Match("", f"built from {file}")
    return None


class _Names:
    """
    Compares names of parts with those of apps, by the words that tell them apart.

    Parameters
    ----------
    apps : list of system.apps.App
        The apps.
    parts : list of parts.Part
        What may run them.
    title : str
        The repo's name.
    """

    def __init__(self, apps, parts, title):
        self.empty = EMPTY_WORDS | set(_words(title))
        folders = {app: _words(app.folder.rstrip("/").rpartition("/")[2]) for app in apps if app.folder}
        self.apps = {}
        for app, words in folders.items():
            self.apps.setdefault(self._telling(words, _shared(folders.values())), []).append(app)
        self.on_parts = _shared([_words(part.name) for part in parts])
        self.on_images = _shared([_words(name) for part in parts if (name := _image_name(part))])

    def _telling(self, words, shared):
        """
        Keep the words that tell one from the others.

        Parameters
        ----------
        words : list of str
            The words of a name.
        shared : set of str
            Those that all have.

        Returns
        -------
        tuple of str
            The rest, or all when none is left.
        """
        return tuple(word for word in words if word not in self.empty and word not in shared) or tuple(words)

    def match(self, part):
        """
        Match a part by the name of its image, and by its own.

        Parameters
        ----------
        part : parts.Part
            The part.

        Returns
        -------
        Match or None
            The app of the same name. None when the two names lead to different apps.
        """
        image = _image_name(part)
        by_image = self.apps.get(self._telling(_words(image), self.on_images), []) if image else []
        by_name = self.apps.get(self._telling(_words(part.name), self.on_parts), [])
        if part.sort == "bucket":  # only a web page can be in one
            by_name, by_image = [app for app in by_name if app.icon == "browser"], []
        both = {app.folder for app in (*by_image, *by_name)}
        if len(both) != 1:
            return None
        return Match(both.pop(), f"the image is called {image}" if by_image else f"it is called {part.name}")


def _words(name):
    """
    Cut a name into words.

    Parameters
    ----------
    name : str
        The name.

    Returns
    -------
    list of str
        In small letters, each without the ``s`` of more than one.
    """
    words = re.findall(r"[a-z]+|\d+", re.sub(r"([a-z])([A-Z])", r"\1-\2", name).lower())
    return [word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word for word in words]


def _shared(names):
    """
    List the words that all names have.

    Parameters
    ----------
    names : collections.abc.Iterable of list of str
        The words of each name.

    Returns
    -------
    set of str
        The words. None when there is only one name.
    """
    names = [set(words) for words in names]
    return set.intersection(*names) if len(names) > 1 else set()


def _by_same_image(parts, found):
    """
    Match what runs the same image as something that is matched, as a worker beside its web server.

    Parameters
    ----------
    parts : list of parts.Part
        What may run an app.
    found : dict of str to Match
        The matches so far, which this adds to.
    """
    images = {}
    for part in parts:
        if part.address in found and part.containers and _image_name(part):
            images.setdefault(say(part.containers[0].image), set()).add((found[part.address].app, part.name))
    for part in parts:
        known = images.get(say(part.containers[0].image)) if part.containers and part.address not in found else None
        if known and len({app for app, _ in known}) == 1:
            app, name = min(known)
            found[part.address] = Match(app, f"it runs the same image as {name}")


def _by_port(parts, found, apps, texts):
    """
    Match what is left by a port that only one app and one part have.

    Parameters
    ----------
    parts : list of parts.Part
        What may run an app.
    found : dict of str to Match
        The matches so far, which this adds to.
    apps : list of system.apps.App
        The apps.
    texts : dict of str to str
        What the settings files hold, by path.
    """
    on_apps, on_parts, taken = {}, {}, {one.app for one in found.values()}
    for app in apps:
        for port in LISTENS.findall(texts.get(posixpath.join(app.folder, "Dockerfile"), "")):
            on_apps.setdefault(int(port), []).append(app.folder)
    for part in parts:
        for port in {port for box in part.containers for port in box.ports}:
            on_parts.setdefault(port, []).append(part)
    for port in sorted(on_apps.keys() & on_parts.keys() - USUAL_PORTS):
        (app, *more), (part, *others) = on_apps[port], on_parts[port]
        if not more and not others and app not in taken and part.address not in found:
            found[part.address] = Match(app, f"both listen on port {port}")
