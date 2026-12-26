"""WH040: a background job that overwrites the status that a request has set in the meantime."""

from ..entries.find import entries
from ..layout.contents import owners
from ..machines.carriers import carriers
from ..machines.diagram import plain, writer
from .boxes import call_box, function_picture
from .rule import Hit, Rule

DEEPEST = 5
"""How many callers up from a change the search for what starts it goes."""

MOST = 5
"""How many more changes of the job are shown."""


class _Starts:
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


def _hits(db):
    """
    Show each status that a request and a job race for.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.

    Yields
    ------
    rule.Hit
        One for each status, at the first job that overwrites one that only a request sets.
    """
    starts, found = None, []
    for carrier in carriers(db):
        sets = [use for use in carrier.uses if use.how == "sets" and use.state] if carrier.kind == "column" else []
        if len({use.state for use in sets}) < 2 or all(use.picks for use in sets):
            continue
        starts = starts or _Starts(db)
        jobs = [use for use in sets if starts.of(use.node) and "route" not in starts.of(use.node)]
        theirs = {carrier.start, *(use.state for use in jobs)}
        asked = [use for use in sets if set(starts.of(use.node)) == {"route"} and use.state not in theirs]
        races = [(use, job) for job in jobs if not job.picks for use in asked if use.state not in job.never]
        if races:
            use, job = races[0]
            others = list(dict.fromkeys(other for _, other in races if other != job))
            found.append((job.file, job.line, carrier.name, (carrier, use, job, next(iter(starts.of(job.node))), others[:MOST])))
    for *_, race in sorted(found, key=lambda one: one[:3]):
        yield _hit(db, *race)


def _hit(db, carrier, first, last, kind, others):
    """
    Describe one.

    Parameters
    ----------
    db : sqlite3.Connection
        The store.
    carrier : machines.carriers.Carrier
        The status.
    first, last : machines.carriers.Use
        The change that a request makes and the one that the job makes.
    kind : str
        What starts the job: ``queue`` or ``timer``.
    others : list of machines.carriers.Use
        More changes by jobs that overwrite it.

    Returns
    -------
    rule.Hit
        What to report.
    """
    code, other = function_picture(db, last.node), function_picture(db, first.node)
    was, becomes = plain(first.state), plain(last.state)
    path = [
        (call_box(other, first.line)["id"], f"a request sets {carrier.name} to {was} ({first.file}:{first.line})"),
        (call_box(code, last.line)["id"], f"the job sets it to {becomes} all the same (L{last.line})"),
    ]
    why = [
        f"A request can set {carrier.name} to {was} while {writer(db, last.node)} runs, which a {kind} starts.",
        f"{writer(db, last.node)} then sets it to {becomes}, and its query doesn't ask what the status is by then. {was} is lost.",
    ]
    marks = [
        {"line": last.line, "kind": "cause", "step": 2, "note": f"sets {becomes}, whatever the status is by now"},
        {"file": first.file, "line": first.line, "kind": "cause", "step": 1, "note": f"sets {was}"},
    ]
    marks += [{"file": use.file, "line": use.line, "kind": "effect", "note": f"sets {plain(use.state)} the same way"} for use in others]
    return Hit(code, path, why, marks, "med", carrier.name, other)


RULE = Rule(
    "WH040",
    "Job that overwrites what a request has set",
    "high",
    (
        "The job may be stopped before the request changes the status.",
        "A lock around both changes may keep them apart.",
        "The database may refuse the change, with a trigger or a constraint.",
    ),
    _hits,
)
"""The rule."""
