"""Say what production shows about each finding."""

from .boxes import Boxes
from .spread import say_time

NO_STEPS = ("loop-head", "function", "state")
"""Kinds of boxes that stand for more than the code on their line."""

NEEDS_A_TABLE = "WH025"
"""The rule about how the database looks for rows. What the server says about the table bears on it."""


def with_evidence(graph, findings):
    """
    Add to a map what production shows about its findings, for the page.

    Parameters
    ----------
    graph : dict
        The map with its ``runtime``, from `measure.with_runtime`. It is left as it is.
    findings : dict
        The parsed findings.json. It isn't changed: production never makes a finding and never takes one away.

    Returns
    -------
    dict
        The map with ``evidence`` in its ``runtime``, as graph.json's schema has it. The map itself when there are no numbers,
        and when the findings bring their own, as the sample's do.
    """
    runtime = graph.get("runtime", {})
    if not {"metrics", "db_queries"} & set(runtime) or any("runtime" in finding for finding in findings["findings"]):
        return graph
    shown = _Shown(graph)
    evidence = [said for finding in findings["findings"] if (said := shown.about(finding))]
    return {**graph, "runtime": {**runtime, "evidence": evidence}} if evidence else graph


class _Shown:
    """
    What the numbers say, by the place in the code.

    Parameters
    ----------
    graph : dict
        The map with its ``runtime``.
    """

    def __init__(self, graph):
        runtime = graph["runtime"]
        self.boxes, self.box = Boxes(graph), {box["id"]: box for box in graph["nodes"]}
        self.titles = {picture["id"]: picture["title"] for picture in graph["graphs"]}
        self.metrics = {one["node"]: one for one in runtime.get("metrics", ())}
        self.traces, self.queries = runtime.get("traces", []), runtime.get("db_queries", [])
        self.tables = {one["table"]: one for one in runtime.get("db_schema", ()) if "note" in one}
        self.uses = {}
        for box in graph["nodes"]:
            for use in box.get("table", {}).get("uses", ()):
                self.uses.setdefault(use["at"], []).append(box["id"])

    def about(self, finding):
        """
        Say what production shows about a finding.

        Parameters
        ----------
        finding : dict
            As findings.json has it.

        Returns
        -------
        dict or None
            As graph.json's schema has an ``evidence``. None when nothing is known about its code.
        """
        function = self.boxes.base.get(finding["stack"][-1]["graph"])
        marks = [mark for mark in finding["marks"] if mark["kind"] == "cause"]
        places = self._places(function, {mark["line"] for mark in marks})
        trace, said = self._in_a_trace(places)
        said += [self._query(query) for query in self.queries if query.get("from") in places]
        if ran := self.metrics.get(f"{function}#fn"):
            failed = f"{ran['error_pct']}%" if ran["error_pct"] else "none"
            said.append(
                f"{self.titles[function]} ran {ran['calls_per_s']:,} times a second. "
                f"95 of 100 took {say_time(ran['p95_ms'])} or less, and {failed} failed."
            )
        seen = bool(said)
        if finding["rule"] == NEEDS_A_TABLE:
            tables = dict.fromkeys(box for mark in marks for box in self.uses.get(f"{mark['file']}:{mark['line']}", ()))
            said += [f"{self.box[box]['label']}: {self.tables[box]['note']}" for box in tables if box in self.tables]
        if not said:
            return None
        return {"finding": finding["id"], "says": said, "seen": seen, **trace}

    def _places(self, function, lines):
        """
        Find the boxes of the code on some lines of a function.

        Parameters
        ----------
        function : str
            The id of the function's picture.
        lines : set of int
            The lines.

        Returns
        -------
        set of str
            Their ids, on every picture that shows them.
        """
        steps = self.boxes.of_step.get(function, {}).items()
        return {box for (line, _), found in steps if line in lines for box in found if self.box[box]["kind"] not in NO_STEPS}

    def _in_a_trace(self, places):
        """
        Find the slowest trace in which some code took the longest.

        Parameters
        ----------
        places : set of str
            The boxes of the code.

        Returns
        -------
        dict
            ``trace``, the flow of that trace, and ``step``, the box of the code in it. Empty when it is in none.
        list of str
            What to say about it.
        """
        found, most, said = {}, -1, []
        for trace in self.traces:
            steps = [span for span in trace["spans"] if span.get("node") in places]
            took = sum(span["duration_ms"] for span in steps)
            if steps and took > most and "graph" in trace:
                most, times = took, sum(span.get("times", 1) for span in steps)
                found = {"trace": trace["graph"], "step": steps[0]["node"]}
                often = "once" if times == 1 else f"{times:,} times"
                name = " and ".join(dict.fromkeys(span["name"] for span in steps))
                said = [f"In the slowest {trace['title']}, {name} ran {often} and took {say_time(took)} of {say_time(trace['total_ms'])}."]
        return found, said

    def _query(self, query):
        """
        Say how a query of this code does in the database.

        Parameters
        ----------
        query : dict
            As graph.json's schema has one of ``db_queries``.

        Returns
        -------
        str
            How often it was done, how long it takes, and how the server does it.
        """
        took = f" It takes {say_time(query['mean_ms'])} on average." if "mean_ms" in query else ""
        way = f" The server {query['plan']}." if "plan" in query else ""
        return f"The database did this query {query['calls']}.{took}{way}"
