"""The smallest map there is: two pictures, three boxes, a loop with no way out and the finding on it."""

GRAPH = {
    "schema_version": 1,
    "graph_rev": "1",
    "app": {"name": "Tiny"},
    "graphs": [
        {"id": "system", "title": "Tiny", "layer": "L0", "kind": "system"},
        {"id": "lp-a", "title": "while (true)", "layer": "L3", "kind": "loop",
         "regions": [{"id": "r", "title": "Body", "nodes": ["lp-a#body"], "source": "// #region body"}]},
    ],
    "nodes": [
        {"id": "system#web", "kind": "service", "label": "Web", "pos": {"x": 0, "y": 0}, "opens": ["lp-a"]},
        {"id": "lp-a#head", "kind": "loop-head", "label": "while (true)", "pos": {"x": 0, "y": 0}, "lines": [2]},
        {"id": "lp-a#body", "kind": "block", "label": "sleep(500)", "pos": {"x": 0, "y": 1}, "lines": [3], "tags": ["wait"]},
    ],
    "edges": [
        {"from": "lp-a#head", "to": "lp-a#body", "kind": "next", "source": "static"},
        {"from": "lp-a#body", "to": "lp-a#head", "kind": "back", "source": "static"},
    ],
    "loops": [{"id": "lp-a", "kind": "poll", "witnesses": {"L3": ["lp-a#head", "lp-a#body"]}, "exits": [], "async": "async"}],
    "machines": [],
    "sources": {"web/a.ts": {"start_line": 1, "lines": ["function a() {", "  while (true) {", "    sleep(500);", "  }", "}"]}},
}
FINDINGS = {
    "schema_version": 1,
    "graph_rev": "1",
    "rules": {"WH001": {"title": "Loop with no reachable exit", "limits": ["A main loop may be meant to run forever."]}},
    "findings": [{
        "id": "wh-0001", "rule": "WH001", "title": "Loop with no reachable exit", "at": "web/a.ts:2", "loop": "lp-a",
        "stack": [{"graph": "lp-a", "nodes": ["lp-a#head", "lp-a#body"]}],
        "path": [{"node": "lp-a#head", "text": "while (true)"}, {"node": "lp-a#body", "text": "back to the top"}],
        "why": ["The condition is the literal true (L2)."], "confidence": "high", "reach": "entry",
        "base_severity": "high", "severity": "high", "status": "open", "is_new": False,
        "marks": [{"file": "web/a.ts", "line": 2, "col_start": 9, "col_end": 13, "kind": "cause", "step": 1}],
    }],
}
