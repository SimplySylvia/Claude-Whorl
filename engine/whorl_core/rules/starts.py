"""Find what starts a function: a request, a job of a queue, or a timer."""

from ..entries.find import entries
from ..layout.contents import owners

DEEPEST = 5
"""How many callers up from a function the search for what starts it goes."""


class Starts:
    """
    Finds what can start a function.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    """

    def __init__(self, db):
        self.owner, self.callers, self.starts, self.known = owners(db), {}, {}, {}
        for caller, target in db.execute("SELECT caller, to_node FROM calls WHERE to_node IS NOT NULL ORDER BY caller, number"):
            self.callers.setdefault(self.owner[target], []).append(self.owner[caller])
        for node, around in db.execute("SELECT id, around FROM nodes WHERE around IS NOT NULL ORDER BY id"):
            if self.owner[node] == node:
                self.callers.setdefault(node, []).append(self.owner[around])
        for one in entries(db):
            for node in one.runs:
                self.starts.setdefault(self.owner[node], one)

    def of(self, node):
        """
        List what starts a function.

        Parameters
        ----------
        node : str
            Its id.

        Returns
        -------
        dict of str to entries.find.Entry
            The nearest one of each kind, by the kind.
        """
        first = self.owner[node]
        if first not in self.known:
            waiting, been, found = [(first, 0)], {first}, {}
            for here, up in waiting:
                if here in self.starts:
                    found.setdefault(self.starts[here].kind, self.starts[here])
                elif up < DEEPEST:
                    new = [caller for caller in dict.fromkeys(self.callers.get(here, ())) if caller not in been]
                    been.update(new)
                    waiting += [(caller, up + 1) for caller in new]
            self.known[first] = found
        return self.known[first]
