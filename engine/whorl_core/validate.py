"""`whorl validate`: check graph.json and findings.json before anything draws them.

The schemas say what each field may hold. The checks here cover what a schema can't: that every id leads somewhere, that
each finding rests on boxes that exist, and that it names a cause in the code.
"""

import json
import sys
from pathlib import Path

from . import schema

MAX_SHOWN = 20


def check_graph(graph):
    """Every problem in a graph.json, as "where: what" lines. Empty means it is good."""
    problems = [f"{where or 'graph.json'}: {what}" for where, what in schema.errors(graph, schema.load("graph"))]
    return problems or _graph_links(graph)


def check_findings(findings, graph):
    """Every problem in a findings.json. `graph` must already have passed check_graph."""
    problems = [f"{where or 'findings.json'}: {what}" for where, what in schema.errors(findings, schema.load("findings"))]
    return problems or _finding_links(findings, graph)


def _graph_links(graph):
    out = []
    graphs = {g["id"]: g for g in graph["graphs"]}
    nodes = {n["id"]: n for n in graph["nodes"]}
    out += _repeats("graphs", graph["graphs"]) + _repeats("nodes", graph["nodes"])
    out += _repeats("loops", graph["loops"]) + _repeats("machines", graph["machines"])

    def need_graph(where, gid):
        if gid not in graphs:
            out.append(f"{where}: no graph is called {gid}")

    def need_node(where, nid):
        if nid not in nodes:
            out.append(f"{where}: no box is called {nid}")

    for g in graph["graphs"]:
        where = f"graph {g['id']}"
        if "code_of" in g:
            need_graph(where, g["code_of"])
        for region in g.get("regions", []):
            for nid in region["nodes"]:
                need_node(f"{where}, region {region['id']}", nid)
                if nid.split("#")[0] != g["id"]:
                    out.append(f"{where}, region {region['id']}: {nid} is on another graph")
    for n in graph["nodes"]:
        where = f"box {n['id']}"
        need_graph(where, n["id"].split("#")[0])
        for gid in n.get("opens", []):
            need_graph(where, gid)
        if "same_as" in n:
            need_node(where, n["same_as"])
    for e in graph["edges"]:
        where = f"wire {e['from']} > {e['to']}"
        need_node(where, e["from"])
        need_node(where, e["to"])
        if e["from"].split("#")[0] != e["to"].split("#")[0]:
            out.append(f"{where}: joins two graphs")
    for loop in graph["loops"]:
        for nid in [n for w in loop["witnesses"].values() for n in w] + loop["exits"]:
            need_node(f"loop {loop['id']}", nid)
    for m in graph["machines"]:
        where = f"machine {m['id']}"
        need_graph(where, m["id"])
        states = {s["name"] for s in m["states"]}
        used = [m["initial"]] + [t[end] for t in m["transitions"] for end in ("from", "to")]
        used += [w["to"] for w in m.get("writers", [])]
        out += [f"{where}: no state is called {s}" for s in dict.fromkeys(used) if s not in states]
        for nid in m.get("services", []) + [w["node"] for w in m.get("writers", [])]:
            need_node(where, nid)
        for f in m.get("functions", []):
            need_graph(where, f["graph"])
    for nid in graph.get("changed", []):
        need_node("changed", nid)

    machines = {m["id"]: {s["name"] for s in m["states"]} for m in graph["machines"]}

    def need_state(where, mid, state=None):
        if mid not in machines:
            out.append(f"{where}: no machine is called {mid}")
        elif state is not None and state not in machines[mid]:
            out.append(f"{where}: machine {mid} has no state called {state}")

    runtime = graph.get("runtime", {})
    for part, keys in (("metrics", ["node"]), ("edges", ["from", "to"]), ("log_patterns", ["node"]),
                       ("db_queries", ["from", "to"]), ("db_labels", ["node"]), ("db_schema", ["table"])):
        for item in runtime.get(part, []):
            for key in keys:
                need_node(f"runtime {part}", item[key])
    for q in runtime.get("db_queries", []):
        if "writes_state" in q:
            need_state(f"runtime db_queries {q['from']}", q["writes_state"]["machine"], q["writes_state"]["to"])
    for t in runtime.get("db_schema", []):
        if "machine" in t:
            need_state(f"runtime db_schema {t['table']}", t["machine"])
    for trace in runtime.get("traces", []):
        for span in trace["spans"]:
            need_node(f"trace {trace['id']}", span["node"])
    for play in graph.get("playthroughs", []):
        where = f"playthrough {play['id']}"
        if "machine" in play:
            need_state(where, play["machine"])
        for gid in play.get("starts_for", []):
            need_graph(where, gid)
        for i, step in enumerate(play["steps"], 1):
            for key in ("node", "from"):
                if key in step:
                    need_node(f"{where}, step {i}", step[key])
            if "state" in step and "machine" in play:
                need_state(f"{where}, step {i}", play["machine"], step["state"])
    return out


def _finding_links(findings, graph):
    out = _repeats("findings", findings["findings"])
    if findings["graph_rev"] != graph["graph_rev"]:
        out.append(f"findings.json is for map {findings['graph_rev']}, but graph.json is map {graph['graph_rev']}")
    graphs = {g["id"] for g in graph["graphs"]}
    nodes = {n["id"] for n in graph["nodes"]}
    loops = {loop["id"] for loop in graph["loops"]}
    known = {f["id"] for f in findings["findings"]}
    out += [f"runtime db_queries {q['from']}: no finding is called {q['finding']}"
            for q in graph.get("runtime", {}).get("db_queries", []) if "finding" in q and q["finding"] not in known]

    for f in findings["findings"]:
        where = f"finding {f['id']}"
        if f["rule"] not in findings["rules"]:
            out.append(f"{where}: rule {f['rule']} isn't in rules")
        if "loop" in f and f["loop"] not in loops:
            out.append(f"{where}: no loop is called {f['loop']}")
        if not any(m["kind"] == "cause" for m in f["marks"]):
            out.append(f"{where}: has no cause mark, so nothing in the code shows why it fired")
        if f["status"] == "dismissed" and "dismiss" not in f:
            out.append(f"{where}: is dismissed with no reason")
        for level in f["stack"]:
            if level["graph"] not in graphs:
                out.append(f"{where}: no graph is called {level['graph']}")
            out += [f"{where}: {nid} isn't on graph {level['graph']}" for nid in level["nodes"]
                    if nid.split("#")[0] != level["graph"]]
        used = [nid for level in f["stack"] for nid in level["nodes"]] + [step["node"] for step in f["path"]]
        triage = f.get("triage", {})
        used += triage.get("cites", []) + [c for a in triage.get("answers", []) for c in a["cites"]]
        out += [f"{where}: no box is called {nid}" for nid in dict.fromkeys(used) if nid not in nodes]
        for mark in f["marks"]:
            out += [f"{where}, mark at {mark['file']}:{mark['line']}: {what}" for what in _mark(mark, f, graph["sources"])]
    return out


def _mark(mark, finding, sources):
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


def _repeats(name, items):
    seen, out = set(), []
    for item in items:
        if item["id"] in seen:
            out.append(f"{name}: {item['id']} is there twice")
        seen.add(item["id"])
    return out


def count(n, word):
    return f"{n} {word if n == 1 else word + ('es' if word.endswith('x') else 's')}"


def _read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except FileNotFoundError:
        return None, "is missing"
    except (OSError, UnicodeDecodeError) as e:
        return None, f"can't be read: {e}"
    except json.JSONDecodeError as e:
        return None, f"isn't JSON: {e.msg} at line {e.lineno}, column {e.colno}"


def load(folder):
    """Read a map. Returns graph, findings, and what's wrong as (file name, problems), one per file read."""
    folder, findings = Path(folder), None
    graph, broken = _read(folder / "graph.json")
    checked = [("graph.json", [f"graph.json: {broken}"] if broken else check_graph(graph))]
    if not checked[0][1]:
        findings, broken = _read(folder / "findings.json")
        checked.append(("findings.json", [f"findings.json: {broken}"] if broken else check_findings(findings, graph)))
    return graph, findings, checked


def report(name, problems):
    """Print what's wrong with one file."""
    print(f"✗ {name}: {count(len(problems), 'problem')}", file=sys.stderr)
    for line in problems[:MAX_SHOWN]:
        print(f"    {line}", file=sys.stderr)
    if len(problems) > MAX_SHOWN:
        print(f"    … {len(problems) - MAX_SHOWN} more", file=sys.stderr)


def summary(graph, findings):
    counts = (("picture", graph["graphs"]), ("box", graph["nodes"]), ("finding", findings["findings"]))
    return ", ".join(count(len(items), word) for word, items in counts)


def run(args):
    graph, findings, checked = load(args.folder)
    for name, problems in checked:
        if problems:
            report(name, problems)
            return 1
        print(f"✓ {name}")
    print(f"  {summary(graph, findings)}")
    return 0


def add_command(commands):
    parser = commands.add_parser("validate", help="check graph.json and findings.json in a folder")
    parser.add_argument("folder", nargs="?", default=".whorl", help="default: .whorl")
    parser.set_defaults(run=run)
