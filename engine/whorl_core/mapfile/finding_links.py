"""Check that each finding rests on boxes that exist and names a cause in the code."""

from .graph_links import picture_of
from .repeats import repeats


def problems(findings, graph):
    """
    List every finding that the map doesn't back.

    Parameters
    ----------
    findings : dict
        A findings.json that fits its schema.
    graph : dict
        A graph.json with no problems.

    Returns
    -------
    list of str
        One line per problem, as ``where: what``.
    """
    known = {f["id"] for f in findings["findings"]}
    out = repeats("findings", findings["findings"])
    if findings["graph_rev"] != graph["graph_rev"]:
        out.append(f"findings.json is for map {findings['graph_rev']}, but graph.json is map {graph['graph_rev']}")
    out += [
        f"runtime db_queries {q.get('from', q['to'])}: no finding is called {q['finding']}"
        for q in graph.get("runtime", {}).get("db_queries", [])
        if "finding" in q and q["finding"] not in known
    ]
    ids = {kind: {one["id"] for one in graph[kind]} for kind in ("graphs", "nodes", "loops")}
    for finding in findings["findings"]:
        where = f"finding {finding['id']}"
        out += [f"{where}: {what}" for what in _record(finding, findings["rules"], ids["loops"])]
        out += [f"{where}: {what}" for what in _boxes(finding, ids["graphs"], ids["nodes"])]
        for mark in finding["marks"]:
            at = f"{where}, mark at {mark['file']}:{mark['line']}"
            out += [f"{at}: {what}" for what in _mark(mark, finding, graph["sources"])]
    return out


def _record(finding, rules, loops):
    """
    Check a finding's rule, loop, cause and dismissal.

    Parameters
    ----------
    finding : dict
        One finding.
    rules : dict
        The rules in findings.json, by id.
    loops : set of str
        The ids of all loops on the map.

    Yields
    ------
    str
        What is wrong.
    """
    if finding["rule"] not in rules:
        yield f"rule {finding['rule']} isn't in rules"
    if "loop" in finding and finding["loop"] not in loops:
        yield f"no loop is called {finding['loop']}"
    if not any(mark["kind"] == "cause" for mark in finding["marks"]):
        yield "has no cause mark, so nothing in the code shows why it fired"
    if finding["status"] == "dismissed" and "dismiss" not in finding:
        yield "is dismissed with no reason"


def _boxes(finding, pictures, boxes):
    """
    Check every box a finding or its explanation refers to.

    Parameters
    ----------
    finding : dict
        One finding.
    pictures, boxes : set of str
        The ids of all pictures and of all boxes on the map.

    Yields
    ------
    str
        What is wrong.
    """
    for level in finding["stack"]:
        if level["graph"] not in pictures:
            yield f"no graph is called {level['graph']}"
        for node_id in level["nodes"]:
            if picture_of(node_id) != level["graph"]:
                yield f"{node_id} isn't on graph {level['graph']}"
    triage = finding.get("triage", {})
    used = [node_id for level in finding["stack"] for node_id in level["nodes"]]
    used += [step["node"] for step in finding["path"]]
    used += triage.get("cites", []) + [cite for answer in triage.get("answers", []) for cite in answer["cites"]]
    for node_id in dict.fromkeys(used):
        if node_id not in boxes:
            yield f"no box is called {node_id}"


def _mark(mark, finding, sources):
    """
    Check one mark in the code.

    Parameters
    ----------
    mark : dict
        A mark of the finding.
    finding : dict
        The finding, for its path.
    sources : dict
        The lines of code the map holds, by file.

    Yields
    ------
    str
        What is wrong.

    Notes
    -----
    A mark in a file or on a line the map holds no code for can't be checked for length, and passes.
    """
    if mark.get("step", 1) > len(finding["path"]):
        yield f"shows step {mark['step']}, and the path has {len(finding['path'])}"
    if mark["kind"] == "span" and "end_line" not in mark:
        yield "is a span with no end_line"
    if mark.get("end_line", mark["line"]) < mark["line"]:
        yield "ends before it starts"
    if ("col_start" in mark) != ("col_end" in mark):
        yield "needs both col_start and col_end, or neither"
    elif mark.get("col_end", 1) <= mark.get("col_start", 0):
        yield "ends before it starts"
    source = sources.get(mark["file"])
    if source is None or "col_end" not in mark:
        return
    i = mark["line"] - source["start_line"]
    if 0 <= i < len(source["lines"]) and mark["col_end"] > len(source["lines"][i]):
        yield "runs past the end of the line"
