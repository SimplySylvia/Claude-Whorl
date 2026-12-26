"""What a tool is, and the map it reads."""

from collections.abc import Callable
from typing import NamedTuple

from ..names.things import functions, ways_in
from ..packages import PackagesMissing, ready
from ..rules.dismissed import read_dismissed
from ..rules.run import check
from ..rules.settings import read_settings
from ..source.files import repo_root
from ..store.update import update


class CantAnswer(Exception):
    """A tool has no answer. The message says why, and what to ask instead, in words for Claude."""


class Tool(NamedTuple):
    """
    Something Claude can ask.

    Attributes
    ----------
    name : str
        What Claude calls it.
    about : str
        What it is for, and when to use it.
    takes : dict of str to dict
        The JSON Schema of each argument, by name.
    needs : tuple of str
        The arguments that must be there.
    answer : collections.abc.Callable
        Takes a `Map` and the arguments, and gives the answer as text.
    writes : bool
        Whether it keeps something. Only Claude's own words are ever written.
    """

    name: str
    about: str
    takes: dict
    needs: tuple
    answer: Callable
    writes: bool = False

    def schema(self):
        """
        Describe the arguments.

        Returns
        -------
        dict
            A JSON Schema.
        """
        return {"type": "object", "properties": self.takes, "required": list(self.needs), "additionalProperties": False}


class Map:
    """
    A repo's map, as fresh as the files on disk.

    Parameters
    ----------
    folder : str or pathlib.Path
        Any folder in the repo.
    tell : collections.abc.Callable
        Called with a line for the person when something slow is about to start.

    Attributes
    ----------
    root : pathlib.Path or None
        The top of the repo. None until the first question.
    db : sqlite3.Connection or None
        The store, open while a question is answered.
    """

    def __init__(self, folder, tell):
        self.folder, self.tell, self.root, self.db = folder, tell, None, None
        self._found, self._found_for = [], None
        self._things, self._things_for = {}, None

    def __enter__(self):
        """
        Bring the map up to date and open it.

        Returns
        -------
        Map
            This one.
        """
        self.root = self.root or repo_root(self.folder)
        if not (self.root / ".whorl" / "graph.db").exists():
            raise CantAnswer("This repo has no map yet. The person can make one with /whorl:map.")
        try:
            ready(self.tell)
        except PackagesMissing as e:
            raise CantAnswer(str(e)) from e
        self.db = update(self.root, self.tell).db
        return self

    def __exit__(self, *problem):
        """
        Close the store.

        Parameters
        ----------
        *problem : object
            What went wrong, if anything did.
        """
        self.db.close()

    def findings(self):
        """
        Run the rules, unless nothing changed since the last time.

        Returns
        -------
        list of dict
            Every finding, as findings.json holds it.
        """
        [revision] = self.db.execute("SELECT value FROM meta WHERE key = 'graph_rev'").fetchone()
        wanted, dismissed = read_settings(self.root), read_dismissed(self.root)
        now = (revision, wanted, dismissed)
        if now != self._found_for:
            self._found, self._found_for = check(self.db, wanted, dismissed)["findings"], now
        return self._found

    def things(self, kind):
        """
        List what can have a friendly name, unless it was listed already and nothing changed since.

        Parameters
        ----------
        kind : str
            ``app``, ``flow`` or ``function``.

        Returns
        -------
        list of names.things.Thing
            All of that kind.
        """
        [revision] = self.db.execute("SELECT value FROM meta WHERE key = 'graph_rev'").fetchone()
        if revision != self._things_for:
            self._things, self._things_for = {}, revision
        if kind not in self._things and kind == "function":
            self._things["function"] = list(functions(self.db, self.root))
        elif kind not in self._things:
            self._things["app"], self._things["flow"] = ways_in(self.db, self.root)
        return self._things[kind]
