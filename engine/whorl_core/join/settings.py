"""Read what ``tsconfig.json`` and ``package.json`` say about where an import leads."""

import hashlib
import json
import posixpath
import re

COMMENT = re.compile(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', re.S)
"""A text, which is kept, or a comment."""

TRAILING_COMMA = re.compile(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])')
"""A text, which is kept, or a comma before a closing bracket."""


class Settings:
    """
    The settings of a repo.

    Parameters
    ----------
    texts : dict of str to str
        What each settings file holds, by its path.

    Attributes
    ----------
    packages : dict of str to tuple of (str, dict of str to list of str)
        The folder of each package in the repo, by name, and the files its ``package.json`` offers under each path.
    aliases : dict of str to list of tuple of (str, list of str)
        For each folder with a ``tsconfig.json``, the import patterns it sets and where they lead, the most exact first.
    """

    def __init__(self, texts):
        self._read = {path: parse_settings(text) for path, text in sorted(texts.items())}
        self.packages, self.aliases = {}, {}
        for path, said in self._read.items():
            if posixpath.basename(path) == "package.json" and isinstance(said.get("name"), str):
                self.packages.setdefault(said["name"], (posixpath.dirname(path), _offered(said)))
        folders = {}
        for path in self._read:
            if posixpath.basename(path) != "package.json":
                folders.setdefault(posixpath.dirname(path), []).append(path)
        for folder, paths in folders.items():
            # The editor reads tsconfig.json. Some projects only list others there, and keep the patterns in one of those.
            paths.sort(key=lambda path: (posixpath.basename(path) not in ("tsconfig.json", "jsconfig.json"), path))
            self.aliases[folder] = next(filter(None, map(self._patterns, paths)), [])

    def digest(self):
        """
        Hash what the settings mean for imports, so that a new version number in ``package.json`` changes nothing.

        Returns
        -------
        str
            16 hexadecimal digits.
        """
        return hashlib.sha256(json.dumps([self.packages, self.aliases], sort_keys=True).encode()).hexdigest()[:16]

    def _patterns(self, path, seen=()):
        """
        Read the import patterns of a ``tsconfig.json``, or of the one it extends.

        Parameters
        ----------
        path : str
            The file.
        seen : tuple of str, optional
            The files that led here.

        Returns
        -------
        list of tuple of (str, list of str)
            Each pattern and where it leads, from the root of the repo.
        """
        said = self._read.get(path)
        if said is None or path in seen:
            return []
        options = said.get("compilerOptions")
        options = options if isinstance(options, dict) else {}
        base = posixpath.join(posixpath.dirname(path), _word(options.get("baseUrl")) or ".")
        found = []
        if isinstance(options.get("paths"), dict):
            for key, value in options["paths"].items():
                found.append((key, [posixpath.normpath(posixpath.join(base, to)) for to in _words(value)]))
            found.sort(key=lambda item: (-len(item[0].split("*")[0]), item[0]))
        if _word(options.get("baseUrl")):
            found.append(("*", [posixpath.normpath(posixpath.join(base, "*"))]))
        if found:
            return found
        for other in reversed(_words(said.get("extends"))):
            if found := self._patterns(self._extended(path, other), (*seen, path)):
                return found
        return []

    def _extended(self, path, other):
        """
        Find the file that a ``tsconfig.json`` extends.

        Parameters
        ----------
        path : str
            The file that extends it.
        other : str
            What it says: a path, or a file in a package.

        Returns
        -------
        str
            The path. It may not exist.
        """
        if other.startswith("."):
            found = posixpath.join(posixpath.dirname(path), other)
        else:
            name, rest = split_package(other)
            found = posixpath.join(self.packages.get(name, ("node_modules/" + name,))[0], rest or "tsconfig.json")
        found = posixpath.normpath(found)
        return found if found.endswith(".json") else found + ".json"


def split_package(spec):
    """
    Split an import into the package and the path in it.

    Parameters
    ----------
    spec : str
        For example ``@acme/ui/button``.

    Returns
    -------
    name : str
        For example ``@acme/ui``.
    rest : str
        For example ``button``. It may be empty.
    """
    parts = spec.split("/")
    size = 2 if spec.startswith("@") else 1
    return "/".join(parts[:size]), "/".join(parts[size:])


def parse_settings(text):
    """
    Read JSON that may have comments and trailing commas, as these files do.

    Parameters
    ----------
    text : str
        What the file holds.

    Returns
    -------
    dict
        What it says. Empty when it can't be read, because a broken settings file only means fewer imports are followed.
    """
    for noise in (COMMENT, TRAILING_COMMA):
        text = noise.sub(lambda match: match[1] or "", text)
    try:
        said = json.loads(text.removeprefix("\ufeff"))
    except ValueError:
        return {}
    return said if isinstance(said, dict) else {}


def _word(value):
    """
    Take a setting that should be text.

    Parameters
    ----------
    value : object
        The setting.

    Returns
    -------
    str or None
        The text, or None when it is something else.
    """
    return value if isinstance(value, str) else None


def _words(value):
    """
    Take a setting that may be one text or several, at any depth.

    Parameters
    ----------
    value : object
        The setting.

    Returns
    -------
    list of str
        Every text in it, in order.
    """
    if isinstance(value, str):
        return [value]
    inside = value.values() if isinstance(value, dict) else value if isinstance(value, list) else ()
    return [word for item in inside for word in _words(item)]


def _offered(said):
    """
    List the files a package offers to the others.

    Parameters
    ----------
    said : dict
        Its ``package.json``.

    Returns
    -------
    dict of str to list of str
        The files, by the path after the package's name. The package itself is ``.``.
    """
    exports = said.get("exports")
    if isinstance(exports, dict) and any(key.startswith(".") for key in exports):
        return {key.removeprefix("./"): _words(value) for key, value in exports.items()}
    mains = [word for key in ("source", "module", "main", "types") if (word := _word(said.get(key)))]
    return {".": _words(exports) + mains}
