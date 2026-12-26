"""Say what is known about a change besides its code: measured in production, checked on the branch, and expected."""

from typing import NamedTuple

from ..runtime.boxes import Boxes
from ..runtime.evidence import NO_STEPS
from ..runtime.spread import say_time

ROWS = 4
"""How many checks are shown. More belong in the description."""

_WORDS = {"type": "string", "minLength": 1}

PROOF = {
    "type": "object",
    "description": (
        "Only for a fix of something slow or broken. Adds three columns below the picture. What production shows comes from Whorl's own"
        " numbers. A column that nothing is known for says so"
    ),
    "additionalProperties": False,
    "properties": {
        "private": {
            "type": "boolean",
            "description": "True only when you looked and the repo is private. Else production's numbers are left out",
        },
        "checked": {
            "type": "object",
            "description": "What you ran on this branch and on the code before it, and what came out. Never what you think comes out",
            "additionalProperties": False,
            "required": ["how", "rows"],
            "properties": {
                "how": {**_WORDS, "description": "What was run, such as: one order of 41 lines, 20 runs each"},
                "rows": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": ROWS,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["what", "after"],
                        "properties": {
                            "what": {**_WORDS, "description": "Such as: time to build the receipt"},
                            "before": {**_WORDS, "description": "Such as: 1,840 ms. Leave it out when only this branch was run"},
                            "after": {**_WORDS, "description": "Such as: 71 ms"},
                        },
                    },
                },
            },
        },
        "expected": {
            "type": "object",
            "description": "Your estimate of what production will show. It is marked as one",
            "additionalProperties": False,
            "required": ["says", "why"],
            "properties": {
                "says": {**_WORDS, "description": "In a few words, such as: about 0.5 s"},
                "why": {**_WORDS, "description": "What it follows from, in a sentence"},
            },
        },
    },
}
"""What is told about a change, as a JSON Schema. Production's numbers aren't in it, since nobody but the script gives them."""


class Column(NamedTuple):
    """
    One of the three columns.

    Attributes
    ----------
    title : str
        What sort of proof it is.
    under : str
        Where it comes from.
    big : str, optional
        The one number to look at.
    lines : tuple of str, optional
        What to say about it.
    share : float, optional
        How much of the time goes to the code of this picture, from 0 to 1. None when that isn't known.
    rows : tuple of tuple of (str, str, str), optional
        What was checked, and what came out before and after.
    nothing : str, optional
        Why the column has no more than this. Empty when it has.
    """

    title: str
    under: str = ""
    big: str = ""
    lines: tuple = ()
    share: float = None
    rows: tuple = ()
    nothing: str = ""


def columns_of(both, numbers, told):
    """
    Fill the three columns.

    Parameters
    ----------
    both : changed.Both
        The picture before and after.
    numbers : tuple of (dict, dict) or None
        The map before the change, and its ``runtime``. None when there are no numbers.
    told : dict
        As `PROOF` has it.

    Returns
    -------
    list of Column
        Measured in production, checked on this branch, and expected. Empty when there is nothing for any of them.
    """
    seen = Column("Measured in production")
    if not told.get("private"):
        seen = seen._replace(nothing="Left out. It is shown only when the repo is private.")
    elif not (found := numbers and both.before and _seen(numbers, both.before["graph"])):
        seen = seen._replace(nothing="There are no numbers for this code.")
    else:
        seen = seen._replace(**found)
    ran = Column("Checked on this branch", nothing="Nothing was measured on this branch.")
    if checked := told.get("checked"):
        rows = tuple((row["what"], row.get("before", ""), row["after"]) for row in checked["rows"])
        ran = Column(ran.title, checked["how"], rows=rows)
    later = Column("Expected once it ships", "An estimate, not measured", nothing="There is no estimate.")
    if expected := told.get("expected"):
        later = later._replace(big=expected["says"], lines=(expected["why"],), nothing="")
    three = [seen, ran, later]
    return [] if all(one.nothing for one in three) else three


def _seen(numbers, picture):
    """
    Find what production shows about the code of a picture.

    Parameters
    ----------
    numbers : tuple of (dict, dict)
        The map and its ``runtime``.
    picture : dict
        The picture, as graph.json's schema has a ``graph``.

    Returns
    -------
    dict or None
        The parts of its `Column`. For code inside a request, they are about the request in which it took the longest, since that is
        what a person waits for. None when nothing is known.
    """
    graph, runtime = numbers
    boxes, metrics = Boxes(graph), {one["node"]: one for one in runtime.get("metrics", ())}
    of, share, said = picture["id"], None, ()
    if picture["kind"] in ("function", "loop"):
        function = boxes.base[of]
        places = _steps(graph, boxes, function, picture)
        flow, share, said = _slowest(runtime.get("traces", ()), places)
        of = flow or function
        said += tuple(_asked(one) for one in runtime.get("db_queries", ()) if one.get("from") in places)
    shown = next((metrics[box] for box in (*boxes.of_flow.get(of, ()), f"{of}#fn") if box in metrics), None)
    if not shown and not said:
        return None
    found = {"under": f"{runtime['source']}, {runtime['window']}", "share": share, "lines": said}
    if shown:
        name = next(one["title"] for one in graph["graphs"] if one["id"] == of)
        budget = f", against a budget of {say_time(shown['budget_ms'])}" if "budget_ms" in shown else ""
        failed = f" {shown['error_pct']}% fail." if shown["error_pct"] else ""
        found["big"] = say_time(shown["p95_ms"])
        found["lines"] = (f"95 of 100 times, {name} takes this long or less{budget}.{failed}", *said)
    return found


def _steps(graph, boxes, function, picture):
    """
    Find every box that stands for a step of a picture.

    Parameters
    ----------
    graph : dict
        The map.
    boxes : runtime.boxes.Boxes
        Its boxes.
    function : str
        The id of the function that the code is in.
    picture : dict
        The picture.

    Returns
    -------
    set of str
        Their ids, on all pictures.
    """
    kinds = {box["id"]: box["kind"] for box in graph["nodes"]}
    first, last = picture["start_line"], picture.get("end_line", float("inf"))
    steps = boxes.of_step.get(function, {}).items()
    return {box for (line, _), found in steps if first <= line <= last for box in found if kinds[box] not in NO_STEPS}


def _slowest(traces, places):
    """
    Find the slowest trace in which some steps took the longest.

    Parameters
    ----------
    traces : list of dict
        As graph.json's schema has them.
    places : set of str
        The boxes of the steps.

    Returns
    -------
    str or None
        The flow of that trace.
    float or None
        How much of its time the steps took, from 0 to 1.
    tuple of str
        That in words.
    """
    took = []
    for at, trace in enumerate(traces):
        steps = [span for span in trace["spans"] if span.get("node") in places]
        if steps and "graph" in trace and trace["total_ms"]:
            took.append((sum(span["duration_ms"] for span in steps), -at, trace, steps))
    if not took:
        return None, None, ()
    ms, _, trace, steps = max(took, key=lambda one: one[:2])
    times, share = sum(span.get("times", 1) for span in steps), min(1.0, ms / trace["total_ms"])
    names = " and ".join(dict.fromkeys(span["name"] for span in steps))
    often = "once" if times == 1 else f"{times:,} times"
    return trace["graph"], share, (f"In the slowest one, {names} ran {often} and took {say_time(ms)} of {say_time(trace['total_ms'])}.",)


def _asked(query):
    """
    Say how a query of the code does in the database.

    Parameters
    ----------
    query : dict
        As graph.json's schema has one of ``db_queries``.

    Returns
    -------
    str
        A sentence or two.
    """
    took = f" It takes {say_time(query['mean_ms'])} on average." if "mean_ms" in query else ""
    return f"The database did its query {query['calls']}.{took}"


def in_words(columns):
    """
    Write the columns as sentences, for the alt text and for below a Mermaid drawing.

    Parameters
    ----------
    columns : list of Column
        From `columns_of`.

    Returns
    -------
    list of tuple of (str, str)
        The title of each, and what it says.
    """
    said = []
    for one in columns:
        rows = [f"{what}: {f'{before} before, {after} after' if before else after}" for what, before, after in one.rows]
        parts = [one.under and f"{one.under}.", one.big and f"{one.big}.", *one.lines, rows and f"{'; '.join(rows)}.", one.nothing]
        said.append((one.title, " ".join(part for part in parts if part)))
    return said
