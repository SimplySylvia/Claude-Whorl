"""What production says about each box of the map."""

import json

import pytest
from tracing import NOW, span, write_traces
from whorl_core.__main__ import main
from whorl_core.runtime.measure import with_runtime

CODE = {
    "package.json": '{"name": "shop", "scripts": {"start": "node ."}, "dependencies": {"express": "5", "pg": "8", "bullmq": "5"}}',
    "src/server.ts": """import express from "express";
import { orders } from "./orders";
const app = express();
app.use("/api/orders", orders);
app.listen(3000);
""",
    "src/db.ts": """import { Pool } from "pg";
import { Queue } from "bullmq";
export const db = new Pool();
export const mails = new Queue("mails");
""",
    "src/orders.ts": """import { Router } from "express";
import { db, mails } from "./db";

async function priceOf(sku: string) {
  return await db.query("SELECT price FROM items WHERE sku = $1", [sku]);
}

async function listOrders(req: any, res: any) {
  const found = await db.query("SELECT * FROM orders LIMIT 20");
  for (const order of found.rows) order.price = await priceOf(order.sku);
  res.json(found.rows);
}

async function addOrder(req: any, res: any) {
  await mails.add("receipt", { to: req.body.mail });
  res.json({});
}

export const orders = Router();
orders.get("/", listOrders);
orders.post("/", addOrder);
""",
    "src/worker.ts": """import { Worker } from "bullmq";

async function sendReceipt(job: any) {
  await fetch("https://mail.example/send");
}

new Worker("mails", sendReceipt);
""",
}
"""A shop with two routes, a queue and a worker."""

LIST = {"kind": 2, "http__request__method": "GET", "http__route": "/api/orders"}
"""What the span of a request for all orders says."""

SQL = {"kind": 3, "db__system": "postgresql"}
"""What the span of a query says."""

ASKED = (
    span("GET", "a", ms=100, **LIST),
    span("GET", "b", ms=200, failed=True, start=NOW + 10**10, **LIST),
    span("query", "c", "a", ms=50, db__statement="SELECT * FROM orders LIMIT 20", **SQL),
    span("priceOf", "d", "a", ms=9),
    span("query", "e", "d", ms=5, db__statement="SELECT price FROM items WHERE sku = $1", **SQL),
    span("query", "f", "d", ms=5, db__statement="SELECT price FROM items WHERE sku = $1", **SQL),
    span("POST", "g", kind=2, http__request__method="POST", http__route="/api/orders"),
    span("add", "h", "g", kind=4, bullmq__queue__operation="add", bullmq__queue__name="mails", bullmq__job__name="receipt"),
    span("job", "i", "h", kind=5, bullmq__queue__operation="process", bullmq__queue__name="mails", bullmq__job__name="receipt"),
    span("GET", "j", "i", kind=3, http__request__method="GET", server__address="mail.example"),
)
"""Ten seconds of the shop, with one of each thing it does."""


@pytest.fixture
def shop(git, write, tmp_path_factory):
    """
    Read spans into the shop.

    Parameters
    ----------
    git : object
        The repo.
    write : collections.abc.Callable
        Writes files in it.
    tmp_path_factory : pytest.TempPathFactory
        Makes the folder for the traces.

    Returns
    -------
    collections.abc.Callable
        Takes messages from `tracing.span`. Gives the repo's ``.whorl`` folder.
    """
    write(CODE)
    traces = tmp_path_factory.mktemp("traces") / "traces.jsonl"

    def read(*spans):
        """
        Run ``whorl ingest``.

        Parameters
        ----------
        *spans : dict
            The spans.

        Returns
        -------
        pathlib.Path
            The ``.whorl`` folder.
        """
        assert main(["ingest", "otel", str(write_traces(traces, *spans)), "--repo", str(git.root)]) == 0
        return git.root / ".whorl"

    return read


def _measured(folder):
    """
    Read what the page is told.

    Parameters
    ----------
    folder : pathlib.Path
        The ``.whorl`` folder.

    Returns
    -------
    tuple of (dict, dict, dict)
        The numbers by the picture's title and the box's label, the rates by the labels of a wire on the first picture, and all
        of it.
    """
    graph = json.loads((folder / "graph.json").read_text(encoding="utf-8"))
    kept = json.loads((folder / "runtime" / "measured.json").read_text(encoding="utf-8"))
    titles, labels = {one["id"]: one["title"] for one in graph["graphs"]}, {one["id"]: one["label"] for one in graph["nodes"]}
    boxes = {(titles[one["node"].partition("#")[0]], labels[one["node"]]): one for one in kept["runtime"]["metrics"]}
    wires = {
        (labels[one["from"]], labels[one["to"]]): one["calls_per_s"]
        for one in kept["runtime"]["edges"]
        if one["from"].startswith("system#")
    }
    return boxes, wires, kept


def test_each_thing_has_its_box_at_every_level(shop):
    boxes, wires, kept = _measured(shop(*ASKED))
    assert kept["share"] == {"on_map": 10, "of": 10}
    calls = {place: one["calls_per_s"] for place, one in boxes.items()}
    assert calls["GET /api/orders", "db.query"] == 0.1
    assert calls["GET /api/orders", "priceOf()"] == 0.1
    assert calls["priceOf()", "db.query"] == 0.2
    assert calls["POST /api/orders", "mails.add"] == 0.1
    assert calls["listOrders()", "db.query"] == 0.1
    assert calls["sendReceipt()", "fetch"] == 0.1
    system = {label: rate for (title, label), rate in calls.items() if ("shop", label) in boxes and title == "shop"}
    assert system == {"shop": 0.4, "PostgreSQL": 0.3, "mails": 0.1}
    assert wires == {("shop", "PostgreSQL"): 0.3, ("shop", "mails"): 0.1, ("mails", "shop"): 0.1}


def test_a_handler_without_a_span_of_its_own_took_as_long_as_its_request(shop):
    boxes, _, _ = _measured(shop(*ASKED))
    [handler] = [one for (title, label), one in boxes.items() if title == "listOrders()" and one["node"].endswith("#fn")]
    assert (handler["p95_ms"], handler["calls_per_s"], handler["error_pct"]) == (198, 0.2, 50.0)


def test_what_is_nowhere_on_the_map_is_named_in_the_log(shop):
    folder = shop(*ASKED, span("job", "k", kind=5, bullmq__queue__operation="process", bullmq__queue__name="gone"))
    assert _measured(folder)[2]["share"] == {"on_map": 10, "of": 11}
    assert (folder / "ingest.log").read_text(encoding="utf-8").splitlines()[1:] == ["1\tshop\tjob\tbullmq gone"]


def test_a_call_that_could_be_two_places_is_put_at_neither(shop, write):
    twice = '  await db.query("SELECT * FROM orders LIMIT 20");\n  res.json(found'
    write({"src/orders.ts": CODE["src/orders.ts"].replace("  res.json(found", twice)})
    boxes, _, _ = _measured(shop(*ASKED))
    assert ("shop", "PostgreSQL") in boxes
    assert not [place for place in boxes if place[0] == "listOrders()" and place[1].startswith("db.query")]


def test_a_slow_request_is_over_its_budget_and_so_is_what_leads_to_it(shop, write):
    write({".whorl/config.toml": '[budgets]\nrequests = "1 s"\n"GET /api/orders" = "50 ms"\n"queue mails" = "1 min"\n'})
    boxes, _, kept = _measured(shop(*ASKED))
    budgets = {place: one["budget_ms"] for place, one in boxes.items() if "budget_ms" in one}
    assert budgets["GET /api/orders", "GET /api/orders"] == budgets["listOrders()", "listOrders()"] == 50
    assert budgets["POST /api/orders", "POST /api/orders"] == 1000
    assert budgets["Queue workers", "mails"] == 60_000
    assert ("shop", "shop") not in budgets
    late = boxes["shop", "shop"]["over"]
    assert (late["p95_ms"], late["budget_ms"]) == (198, 50)
    assert [name for name, _, _ in kept["missed"]] == ["GET /api/orders"]


def test_without_a_budget_nothing_is_too_slow(shop):
    boxes, _, kept = _measured(shop(*ASKED))
    assert not [one for one in boxes.values() if "budget_ms" in one or "over" in one]
    assert kept["missed"] == []


def test_the_slowest_time_of_each_request_is_told_step_by_step(shop):
    first = ASKED[1:2] + ASKED[:1]  # the slower of the two did nothing that is in the traces
    boxes, _, kept = _measured(shop(*first, *(span(f"slow {one}", f"s{one}", "b", ms=1) for one in "xy"), *ASKED[2:]))
    traces = {one["title"]: one for one in kept["runtime"]["traces"]}
    assert set(traces) == {"GET /api/orders", "POST /api/orders", "mails"}
    assert [one["name"] for one in traces["GET /api/orders"]["spans"]] == ["GET /api/orders", "slow x", "slow y"]
    assert traces["GET /api/orders"]["total_ms"] == 200
    assert [(one["service"], one["name"]) for one in traces["mails"]["spans"]] == [("shop", "mails receipt"), ("shop", "GET mail.example")]
    assert boxes["shop", "shop"]["trace"] == traces["GET /api/orders"]["graph"]
    assert boxes["sendReceipt()", "fetch"]["trace"] == traces["mails"]["graph"]


def test_each_step_of_a_trace_leads_to_its_box(shop, git):
    _, _, kept = _measured(shop(*ASKED[:1], *ASKED[2:6]))
    [trace] = kept["runtime"]["traces"]
    steps = [(one["name"], one.get("times"), one["node"].partition("#")[2]) for one in trace["spans"]]
    assert steps == [
        ("GET /api/orders", None, "entry"), ("priceOf", None, "priceOf()"),
        ("SELECT items", 2, "db.query"), ("SELECT orders", None, "db.query"),
    ]


def test_production_changes_neither_the_map_nor_the_findings(shop, git):
    assert main(["export", str(git.root)]) == 0
    files = [git.root / ".whorl" / name for name in ("graph.json", "findings.json")]
    before = [file.read_bytes() for file in files]
    shop(*ASKED)
    assert [file.read_bytes() for file in files] == before


def test_the_page_gets_the_numbers_only_with_the_code_they_were_matched_to(shop, git):
    whorl = git.root / ".whorl"
    shop(*ASKED)
    graph = json.loads((whorl / "graph.json").read_text(encoding="utf-8"))
    assert with_runtime(whorl, graph)["runtime"]["source"] == "OpenTelemetry"
    assert with_runtime(whorl, graph)["integrations"][0]["counts"] == "10 spans · 100% on the map"
    assert "runtime" not in with_runtime(whorl, {**graph, "graph_rev": "other"})


def test_numbers_that_cannot_be_read_leave_the_map_as_it_is(shop, git, capsys):
    folder = shop(*ASKED)
    (folder / "runtime" / "numbers.db").write_text("not a database, but long enough to look at" * 40, encoding="utf-8")
    assert main(["export", str(git.root)]) == 0
    assert "numbers from the traces can't be read" in capsys.readouterr().err
