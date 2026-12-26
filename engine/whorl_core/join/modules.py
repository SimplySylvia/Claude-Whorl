"""Find the file that an import leads to."""

import posixpath

from ..facts.python.imports import MARK
from .settings import split_package

MISSING = "?"
"""What an import leads to when it should be in the repo and isn't among the files Whorl reads."""

ENDINGS = ("", ".ts", ".tsx", ".mts", ".cts", "/index.ts", "/index.tsx", "/index.mts", "/index.cts")
"""What an import may leave out, in the order TypeScript tries them."""

WRITTEN_AS = {".js": (".ts", ".tsx"), ".jsx": (".tsx",), ".mjs": (".mts",), ".cjs": (".cts",)}
"""An import names the file that will be built. These are the ones it may be built from."""

BUILT = ("dist", "build", "lib", "out")
"""Folders a package is built into, usually from ``src``."""


class Modules:
    """
    The files of a repo, as imports see them.

    Parameters
    ----------
    paths : collections.abc.Container of str
        Every code file.
    settings : settings.Settings
        The repo's settings.
    """

    def __init__(self, paths, settings):
        self.paths, self.settings = paths, settings

    def resolve(self, path, spec, looked):
        """
        Find where an import leads.

        Parameters
        ----------
        path : str
            The file with the import.
        spec : str
            What it imports from.
        looked : set of str
            Every path that was tried is added, found or not, so that a file which appears later is noticed.

        Returns
        -------
        str or None
            A file, `MISSING`, or None for a package from outside the repo.
        """
        if spec.startswith(MARK):
            return self._python(path, spec.removeprefix(MARK), looked)
        if spec.startswith("."):
            return self._file(posixpath.join(posixpath.dirname(path), spec), looked) or MISSING
        exact = False
        for pattern, targets in self._aliases(path):
            if (middle := _match(pattern, spec)) is not None:
                exact = exact or pattern != "*"
                for target in targets:
                    if found := self._file(target.replace("*", middle), looked):
                        return found
        name, rest = split_package(spec)
        if name in self.settings.packages:
            return self._in_package(*self.settings.packages[name], rest, looked) or MISSING
        return MISSING if exact else None

    def _python(self, path, module, looked):
        """
        Find the file of a Python module.

        Parameters
        ----------
        path : str
            The file with the import.
        module : str
            Its name, with a dot in front for each folder that it is counted from.
        looked : set of str
            As in `resolve`.

        Returns
        -------
        str or None
            As in `resolve`. Folders are tried from the file's own upwards, and ``src`` in each. A folder with an ``__init__.py`` is
            a package itself, and Python doesn't start there.
        """
        parts = module.lstrip(".").split(".") if module.strip(".") else []
        folder, up = posixpath.dirname(path), len(module) - len(module.lstrip("."))
        if up:
            for _ in range(up - 1):
                folder = posixpath.dirname(folder)
            return self._module(posixpath.join(folder, *parts), looked) or MISSING
        while True:
            package = posixpath.join(folder, "__init__.py")
            looked.add(package)
            if package not in self.paths:
                for start in (folder, posixpath.join(folder, "src")):
                    if found := self._module(posixpath.join(start, *parts), looked):
                        return found
            if not folder:
                return None
            folder = posixpath.dirname(folder)

    def _module(self, base, looked):
        """
        Find the file of a module from its place.

        Parameters
        ----------
        base : str
            The path without an ending.
        looked : set of str
            As in `resolve`.

        Returns
        -------
        str or None
            The file.
        """
        for path in (posixpath.join(base, "__init__.py"), f"{base}.py"):
            looked.add(path)
            if path in self.paths:
                return path
        return None

    def _aliases(self, path):
        """
        Find the import patterns that hold for a file: those of the nearest ``tsconfig.json`` above it.

        Parameters
        ----------
        path : str
            The file.

        Returns
        -------
        list of tuple of (str, list of str)
            The patterns.
        """
        folder = posixpath.dirname(path)
        while folder and folder not in self.settings.aliases:
            folder = posixpath.dirname(folder)
        return self.settings.aliases.get(folder, [])

    def _in_package(self, folder, offered, rest, looked):
        """
        Find a file in one of the repo's own packages.

        Parameters
        ----------
        folder : str
            The package's folder.
        offered : dict of str to list of str
            What it offers, from its ``package.json``.
        rest : str
            The path after the package's name.
        looked : set of str
            As in `resolve`.

        Returns
        -------
        str or None
            The file.
        """
        tried = []
        for pattern, targets in offered.items():
            if (middle := _match(pattern, rest or ".")) is not None:
                tried += [target.replace("*", middle) for target in targets]
        for target in list(tried):
            first, _, inside = target.removeprefix("./").partition("/")
            if first in BUILT:
                tried += [f"src/{inside}", inside]
        for target in [*tried, rest, posixpath.join("src", rest)]:
            if found := self._file(posixpath.join(folder, target), looked):
                return found
        return None

    def _file(self, base, looked):
        """
        Find a file from a path that may lack its ending.

        Parameters
        ----------
        base : str
            The path.
        looked : set of str
            As in `resolve`.

        Returns
        -------
        str or None
            The file.
        """
        base = posixpath.normpath(base)
        for kind in (".d.ts", ".d.mts", ".d.cts"):
            base = base.removesuffix(kind)
        stem, ending = posixpath.splitext(base)
        for path in [*(stem + other for other in WRITTEN_AS.get(ending, ())), *(base + other for other in ENDINGS)]:
            looked.add(path)
            if path in self.paths:
                return path
        return None


def _match(pattern, spec):
    """
    Compare an import with a pattern that may have one ``*``.

    Parameters
    ----------
    pattern : str
        For example ``@/*``.
    spec : str
        The import.

    Returns
    -------
    str or None
        What the ``*`` stands for, or None when they don't match.
    """
    before, star, after = pattern.partition("*")
    if not star:
        return "" if spec == pattern else None
    fits = spec.startswith(before) and spec.endswith(after) and len(spec) >= len(before) + len(after)
    return spec[len(before) : len(spec) - len(after)] if fits else None
