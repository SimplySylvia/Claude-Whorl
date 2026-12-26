"""Follow each call to the function it runs, or say how far it can be followed."""

from typing import NamedTuple

from ..facts.python.imports import MARK
from .modules import MISSING

TOP = "<file>"
"""The code outside every function, as ``facts`` names it."""

DEEPEST = 20
"""How many files or classes one name is followed through. Only names that go round in a circle need more."""


class Lead(NamedTuple):
    """
    Where a call leads.

    Attributes
    ----------
    kind : str
        ``function``: this one. ``value``: something declared in the repo that isn't a function by itself, such as a client
        object, so which function runs isn't known. ``package``: code from outside the repo. ``builtin``: part of the language or the
        browser. ``unresolved``: not known, and ``name`` says why.
    file : str
        The file, for a function or a value.
    name : str
        The function, value, package or builtin.
    found : str
        How it was found: ``syntax``, from names alone, or ``annotation``, from the type a field states.
    """

    kind: str
    file: str
    name: str
    found: str = "syntax"


class Calls:
    """
    Follows calls through a repo.

    Parameters
    ----------
    facts : dict of str to dict
        The facts of each file, by path.
    modules : modules.Modules
        Finds the file an import leads to.

    Attributes
    ----------
    looked : set of str
        Every path the last file's answers rest on, whether it exists or not.
    """

    def __init__(self, facts, modules):
        self.facts, self.modules = facts, modules
        self.looked = set()

    def follow(self, path):
        """
        Follow every call in a file.

        Parameters
        ----------
        path : str
            The file.

        Returns
        -------
        leads : dict of str to list of Lead
            Where each call leads, by function, in the order the facts have them.
        clues : list of list of Lead
            Where the names in each clue lead, in the same way.
        looked : set of str
            Every path these answers rest on. When one of them changes, appears or goes, they must be worked out again.
        """
        self.looked = {path}
        found = {
            name: [self._call(path, name, call["to"].split(".")) for call in function["calls"]]
            for name, function in self._facts(path)["functions"].items()
        }
        clues = [[self._named(path, clue["function"], name) for name in clue["names"]] for clue in self._facts(path)["clues"]]
        return found, clues, self.looked

    def needed(self, path):
        """
        Find the files that a file needs once it runs.

        Parameters
        ----------
        path : str
            The file. `follow` comes first, because this adds to ``looked``.

        Returns
        -------
        list of tuple of (str or None, str)
            For each of its ``needs``, the file, or None when it isn't in the repo, and the use. ``held`` has become ``later`` for a
            ``function``, which is there before any code runs, and ``load`` for anything else.
        """
        found = []
        for one in self._facts(path)["needs"]:
            file, use = self.modules.resolve(path, one["from"], self.looked), one["use"]
            if one.get("name", "*") != "*" and self._inside(path, one["from"], one["name"]):  # from app import mail, which is a file
                file = self.modules.resolve(path, _within(one["from"], one["name"]), self.looked)
                use = "later" if use == "load" else use
            if use == "held":
                use = "later" if all(self._is_function(path, one["from"], name) for name in one["names"]) else "load"
            found.append((None if file == MISSING else file, use))
        return found

    def _is_function(self, path, spec, name):
        """
        Tell whether a file imports a ``function``.

        Parameters
        ----------
        path, spec, name : str
            As in `_exported`.

        Returns
        -------
        bool
            False for an arrow function, which is only there once its line has run.
        """
        found = self._exported(path, spec, name, 0)
        return not isinstance(found, Lead) and self._facts(found[0])["functions"].get(found[1], {}).get("arrow") is False

    def _named(self, path, function, name):
        """
        Follow a name that isn't called where it stands.

        Parameters
        ----------
        path : str
            The file it is in.
        function : str
            The function it is in.
        name : dict
            As `facts.seen.Clue` says.

        Returns
        -------
        Lead
            Where it leads.
        """
        if "from" in name:
            found = self._exported(path, name["from"], name["name"], 0)
            return found if isinstance(found, Lead) else self._member(*found, [])
        if "name" in name:
            return self._call(path, function, name["name"].split("."))
        full = name["here"]
        return Lead("function" if full in self._facts(path)["functions"] else "value", path, full)

    def _facts(self, path):
        """
        Get the facts of a file, and note that they were used.

        Parameters
        ----------
        path : str
            The file.

        Returns
        -------
        dict
            Its facts.
        """
        self.looked.add(path)
        return self.facts[path]

    def _call(self, path, function, parts):
        """
        Follow one call.

        Parameters
        ----------
        path : str
            The file it is in.
        function : str
            The function it is in.
        parts : list of str
            What it calls, split at the dots.

        Returns
        -------
        Lead
            Where it leads.
        """
        if parts[0] == "?":
            return Lead("unresolved", "", "called on a result")
        if parts[0] in ("this", "super"):
            owner = self._owner(path, function)
            if owner is None:
                return Lead("unresolved", "", "this outside a class")
            if parts[0] == "this":
                return self._method(path, owner, parts[1:] or [_maker(path)])  # new this()
            return self._inherited(path, owner, parts[1:] or [_maker(path)], "syntax", 0)
        start = self._declared(path, function, parts)
        return start if isinstance(start, Lead) else self._member(*start)

    def _owner(self, path, function):
        """
        Find the class that ``this`` stands for in a function.

        Parameters
        ----------
        path : str
            The file.
        function : str
            The function. An arrow function has the ``this`` of the code around it.

        Returns
        -------
        str or None
            The class's full name.
        """
        facts = self._facts(path)
        while function:
            owner = function.rpartition(".")[0]
            if owner in facts["classes"] and "/" not in function[len(owner) :]:
                return owner
            if not facts["functions"].get(function, {}).get("arrow"):
                return None
            function = function.rpartition("/")[0]
        return None

    def _declared(self, path, function, parts):
        """
        Find where the first part of a name is declared.

        Parameters
        ----------
        path : str
            The file that uses the name.
        function : str
            The function that uses it. Names inside it come first, then those around it, then imports.
        parts : list of str
            The name, split at the dots.

        Returns
        -------
        Lead or tuple of (str, str, list of str)
            The file, the full name there, and the parts after it. A `Lead` when it isn't declared in the repo.
        """
        facts, first = self._facts(path), parts[0]
        scope = "" if function == TOP else function
        while True:
            around, _, last = scope.rpartition("/")
            if first in facts["functions"].get(scope or TOP, {"names": ()})["names"]:
                full = f"{scope}/{first}" if scope else first
                if scope and not (full in facts["functions"] or full in facts["classes"] or self._holds(facts, full)):
                    return Lead("unresolved", "", "a value made while running")
                return path, full, parts[1:]
            if scope and last == first and facts["functions"].get(scope, {}).get("named"):  # function again() { again() }
                return path, scope, parts[1:]
            if not scope:
                break
            scope = around
        for item in facts["imports"]:
            if first in item["names"]:
                return self._imported(path, item["from"], item["names"][first], parts[1:])
        for item in facts["passed_on"] if path.endswith(".py") else ():  # from settings import *
            found = self._exported(path, item["from"], first, 0)
            if not isinstance(found, Lead):
                return *found, parts[1:]
        return Lead("builtin", "", first)

    @staticmethod
    def _holds(facts, full):
        """
        Tell whether a name inside a function is an object with functions in it.

        Parameters
        ----------
        facts : dict
            The file's facts.
        full : str
            The full name.

        Returns
        -------
        bool
            Whether there are any.
        """
        return any(name.startswith(full + ".") for name in facts["functions"])

    def _imported(self, path, spec, name, rest):
        """
        Follow an imported name into its own file.

        Parameters
        ----------
        path : str
            The file with the import.
        spec : str
            What it imports from.
        name : str
            What the other file calls it, or ``*`` for all of it.
        rest : list of str
            The parts after the name.

        Returns
        -------
        Lead or tuple of (str, str, list of str)
            As `_declared` returns it.
        """
        if spec.startswith(MARK):  # what comes after the name of a package may be a file in it
            parts = [*([] if name == "*" else [name]), *rest]
            for many in range(len(parts), 0, -1):
                if self._inside(path, spec, ".".join(parts[:many])):
                    spec, name, rest = _within(spec, ".".join(parts[:many])), "*", parts[many:]
                    break
        if name == "*":
            if not rest:
                return Lead("unresolved", "", "a whole module called")
            name, rest = rest[0], rest[1:]
        found = self._exported(path, spec, name, 0)
        return found if isinstance(found, Lead) else (*found, rest)

    def _inside(self, path, spec, name):
        """
        Tell whether a name in a Python package is a file of its own.

        Parameters
        ----------
        path, spec : str
            As in `_imported`.
        name : str
            The name, or several with dots.

        Returns
        -------
        bool
            Whether it is one that Whorl reads. False when the package makes the name itself, as with ``from .mail import mail``.
        """
        if self.modules.resolve(path, _within(spec, name), self.looked) in (None, MISSING):
            return False
        package, first = self.modules.resolve(path, spec, self.looked), name.partition(".")[0]
        if package in (None, MISSING) or first not in self._facts(package)["exports"]:
            return True
        # The package may have the name only because it imports that file: from . import mail
        given = [item for item in self._facts(package)["imports"] if item["names"].get(first) == first]
        return any(self.modules.resolve(package, item["from"], self.looked) == package for item in given)

    def _exported(self, path, spec, name, depth):
        """
        Find what a module means by a name it exports, through any files that pass it on.

        Parameters
        ----------
        path : str
            The file with the import.
        spec : str
            What it imports from.
        name : str
            The exported name.
        depth : int
            How many files led here.

        Returns
        -------
        Lead or tuple of (str, str)
            The file that declares it and its name there. A `Lead` when it isn't in the repo or can't be found.
        """
        target = self.modules.resolve(path, spec, self.looked)
        if target is None:
            return Lead("package", "", spec.removeprefix(MARK))
        if target == MISSING or depth > DEEPEST:
            return Lead("unresolved", "", "imported file not read")
        facts = self._facts(target)
        if name in facts["exports"]:
            local = facts["exports"][name]
            for item in facts["imports"]:
                if local in item["names"] and item["names"][local] != "*":
                    return self._exported(target, item["from"], item["names"][local], depth + 1)
            return target, local
        for item in facts["passed_on"]:
            if item["as"] == name and item["name"] != "*":
                return self._exported(target, item["from"], item["name"], depth + 1)
        packages = []
        for item in facts["passed_on"]:
            if item["as"] == "*" and name != "default":
                found = self._exported(target, item["from"], name, depth + 1)
                if not isinstance(found, Lead):
                    return found
                packages += [found] if found.kind == "package" else []
        # With one package passed on whole, the name can only come from there. With two it could be either.
        return packages[0] if len(packages) == 1 else Lead("unresolved", "", "export not found")

    def _member(self, path, name, rest):
        """
        Follow the parts after a declared name.

        Parameters
        ----------
        path : str
            The file that declares it.
        name : str
            Its full name there.
        rest : list of str
            The parts after it.

        Returns
        -------
        Lead
            Where it leads.
        """
        facts = self._facts(path)
        if name in facts["classes"]:
            found = self._method(path, name, rest or [_maker(path)])
            return found if found.kind == "function" or rest else Lead("value", path, name)
        full = ".".join([name, *rest])
        return self._function(path, full, "syntax") if full in facts["functions"] else Lead("value", path, name)

    def _function(self, path, full, found):
        """
        Lead to a function, unless another one in the same place has its name.

        Parameters
        ----------
        path : str
            Its file.
        full : str
            Its full name.
        found : str
            How it was found.

        Returns
        -------
        Lead
            The function. Two in separate blocks of one function can share a name, and then neither is chosen.
        """
        if f"{full}~2" in self._facts(path)["functions"]:
            return Lead("unresolved", "", "two functions with this name")
        return Lead("function", path, full, found)

    def _method(self, path, owner, rest, found="syntax", depth=0):
        """
        Find a method of a class, on the class itself, one of its fields, or a class it extends.

        Parameters
        ----------
        path : str
            The file with the class.
        owner : str
            The class's full name.
        rest : list of str
            The parts after it.
        found : str, optional
            How the class was found.
        depth : int, optional
            How many classes led here.

        Returns
        -------
        Lead
            Where it leads.
        """
        facts = self._facts(path)
        full = ".".join([owner, *rest])
        if full in facts["functions"]:
            return self._function(path, full, found)
        if depth > DEEPEST:
            return Lead("unresolved", "", "method not found")
        kind = facts["classes"][owner]["fields"].get(rest[0])
        if kind is not None and len(rest) > 1:
            held = self._class(path, owner, kind)
            if isinstance(held, Lead):
                return held
            return self._method(*held, rest[1:], "annotation", depth + 1)
        return self._inherited(path, owner, rest, found, depth)

    def _inherited(self, path, owner, rest, found, depth):
        """
        Find a method on the class that a class extends.

        Parameters
        ----------
        path : str
            The file with the class that extends it.
        owner : str
            That class's full name.
        rest : list of str
            The parts after it.
        found : str
            How the class was found.
        depth : int
            How many classes led here.

        Returns
        -------
        Lead
            Where it leads.
        """
        base = self._facts(path)["classes"][owner]["extends"]
        if base is None:
            return Lead("unresolved", "", "method not found")
        held = self._class(path, owner, base)
        return held if isinstance(held, Lead) else self._method(*held, rest, found, depth + 1)

    def _class(self, path, owner, name):
        """
        Find a class by the name another class uses for it.

        Parameters
        ----------
        path : str
            The file of the class that names it.
        owner : str
            That class's full name.
        name : str
            The name.

        Returns
        -------
        Lead or tuple of (str, str)
            The file and the class's full name there. A `Lead` when it isn't a class in the repo.
        """
        start = self._declared(path, owner.rpartition("/")[0] or TOP, name.split("."))
        if isinstance(start, Lead):
            return start if start.kind == "package" else Lead("unresolved", "", "type not followed")
        file, full, rest = start
        return (file, full) if not rest and full in self._facts(file)["classes"] else Lead("unresolved", "", "type not followed")


def _maker(path):
    """
    Name the method that runs when an object of a class is made.

    Parameters
    ----------
    path : str
        The file of the class.

    Returns
    -------
    str
        What the language calls it.
    """
    return "__init__" if path.endswith(".py") else "constructor"


def _within(module, name):
    """
    Write the name of a module in a Python package.

    Parameters
    ----------
    module : str
        The package, as an import has it.
    name : str
        The module's own name.

    Returns
    -------
    str
        Such as ``py:app.mail``, or ``py:.mail`` for one in the same folder.
    """
    return f"{module}{'' if module.endswith('.') else '.'}{name}"
