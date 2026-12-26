"""What production shows about a finding."""

import pytest
from tracing import span, write_traces
from whorl_core.__main__ import main
from whorl_core.mapfile.load import load
from whorl_core.page.write import write_view
from whorl_core.runtime.evidence import with_evidence

CODE = {
    "package.json": '{"name": "shop", "dependencies": {"express": "5", "pg": "8"}}',
    "schema.prisma": "model Order {\n  id String @id\n  owner String\n}\n",
    "src/orders.ts": """import express from "express";
import { Pool } from "pg";
const app = express(), db = new Pool();

async function listOrders(req: any, res: any) {
  const found = await prisma.order.findMany({ where: { owner: req.query.owner } });
  for (const order of found) {
    const item = await db.query("SELECT price FROM items WHERE sku = $1", [order.sku]);
    order.price = item.rows[0].price;
  }
  res.json(found);
}

app.get("/orders", listOrders);
""",
}
"""A route with a query for each item, and one by a column that no index starts with."""


@pytest.fixture
def shop(git, write):
    """
    Map the shop.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    tuple of (dict, dict, dict)
        The map, the findings, and the ids of the findings by their rule.
    """
    write(CODE)
    assert main(["export", str(git.root)]) == 0
    graph, findings, _ = load(git.root / ".whorl")
    return graph, findings, {one["rule"]: one["id"] for one in findings["findings"]}


def box(graph, picture, label, line=None):
    """
    Find a box.

    Parameters
    ----------
    graph : dict
        The map.
    picture : str
        How the id of its picture starts.
    label : str
        What it is called.
    line : int, optional
        Its line.

    Returns
    -------
    str
        Its id.
    """
    fits = [one for one in graph["nodes"] if one["id"].startswith(picture) and one["label"] == label]
    return next(one["id"] for one in fits if line in (None, *one.get("lines", ())))


def evidence(graph, findings, **runtime):
    """
    Get what is shown.

    Parameters
    ----------
    graph, findings : dict
        The map and the findings.
    **runtime : list
        What was measured.

    Returns
    -------
    dict of str to dict
        By the finding's id.
    """
    said = with_evidence({**graph, "runtime": {"source": "x", "window": "y", **runtime}}, findings)
    return {one["finding"]: one for one in said["runtime"].get("evidence", ())}


def trace(flow, title, *spans):
    """
    Write a trace.

    Parameters
    ----------
    flow, title : str
        The flow and its name.
    *spans : tuple of (str, float, int)
        The box of each step, how long it took, and how often it was done.

    Returns
    -------
    dict
        As graph.json's schema has it.
    """
    steps = [{"node": node, "name": "SELECT items", "duration_ms": ms, "times": times} for node, ms, times in spans]
    return {"id": "1", "graph": flow, "title": title, "when": "", "total_ms": 500, "spans": steps}


def test_the_trace_where_its_code_took_the_longest_is_shown(shop):
    graph, findings, ids = shop
    query = box(graph, "flow-", "db.query", 8)
    slow = trace(query.partition("#")[0], "GET /orders", (query, 400, 200), (box(graph, "flow-", "Reply"), 5, 1))
    said = evidence(graph, findings, metrics=[], traces=[trace("flow-0", "GET /other", (query, 3, 1)), slow])[ids["WH015"]]
    assert said["says"] == ["In the slowest GET /orders, SELECT items ran 200 times and took 400 ms of 500 ms."]
    assert (said["seen"], said["trace"], said["step"]) == (True, query.partition("#")[0], query)


def test_how_often_its_function_ran_and_how_the_server_does_its_query(shop):
    graph, findings, ids = shop
    function = box(graph, "fn-", "listOrders()")
    ran = {"node": function, "p95_ms": 1200, "calls_per_s": 3.5, "error_pct": 0.0}
    query = {"from": box(graph, "fn-", "db.query", 8), "to": "db-map#items", "sql": "", "calls": "5,000 times", "mean_ms": 0.31}
    said = evidence(graph, findings, metrics=[ran], db_queries=[{**query, "plan": "goes through items without an index"}])
    assert said[ids["WH015"]]["says"] == [
        "The database did this query 5,000 times. It takes 0.3 ms on average. The server goes through items without an index.",
        "listOrders() ran 3.5 times a second. 95 of 100 took 1.2 s or less, and none failed.",
    ]
    assert "trace" not in said[ids["WH015"]]
    assert said[ids["WH025"]]["says"] == said[ids["WH015"]]["says"][1:]


def test_a_table_alone_does_not_say_that_the_code_ran(shop):
    graph, findings, ids = shop
    table = {"table": box(graph, "db-map", "Order"), "columns": [], "indexes": [], "note": "About 200,000 rows."}
    said = evidence(graph, findings, db_queries=[], db_schema=[table])
    assert list(said) == [ids["WH025"]]
    assert (said[ids["WH025"]]["says"], said[ids["WH025"]]["seen"]) == (["Order: About 200,000 rows."], False)


def test_without_numbers_the_map_stays_as_it_is(shop):
    graph, findings, _ = shop
    assert with_evidence(graph, findings) is graph
    assert not evidence(graph, findings, metrics=[])


def test_the_page_is_told(shop, git, tmp_path):
    asked = {"kind": 2, "http__request__method": "GET", "http__route": "/orders"}
    traces = write_traces(tmp_path / "traces.jsonl", span("GET", "a", ms=100, **asked))
    assert main(["ingest", "otel", str(traces), "--repo", str(git.root)]) == 0
    page = write_view(git.root / ".whorl", *shop[:2]).with_name("data.js").read_text()
    assert '"evidence":[{"finding":"wh-' in page and "listOrders() ran" in page
    assert "listOrders() ran" not in (git.root / ".whorl" / "findings.json").read_text()
