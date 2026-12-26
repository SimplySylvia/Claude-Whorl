"""The three columns below a picture: what production shows, what was checked, and what is expected."""

import json
import re

import pytest
from tracing import NOW, span, write_traces

from whorl_core.__main__ import main
from whorl_core.draw.ask import Wanted, answer

SLOW = """import express from "express";
import { Pool } from "pg";
const app = express(), db = new Pool();

async function listOrders(req: any, res: any) {
  const found = await db.query("SELECT * FROM orders");
  for (const order of found.rows) {
    const item = await db.query("SELECT price FROM items WHERE sku = $1", [order.sku]);
    order.price = item.rows[0].price;
  }
  res.json(found.rows);
}

app.get("/orders", listOrders);
"""

FAST = SLOW.replace(
    """  for (const order of found.rows) {
    const item = await db.query("SELECT price FROM items WHERE sku = $1", [order.sku]);
    order.price = item.rows[0].price;
  }
""",
    """  const items = await db.query("SELECT sku, price FROM items WHERE sku = ANY($1)", [found.rows.map((order) => order.sku)]);
  addPrices(found.rows, items.rows);
""",
)

CHECKED = {
    "how": "one list of 41 orders, 20 runs each",
    "rows": [{"what": "Time to list them", "before": "1,840 ms", "after": "71 ms"}, {"what": "The list itself", "after": "identical"}],
}

EXPECTED = {"says": "about 0.3 s", "why": "The query for each order is most of the time today."}

COLUMNS = ["Measured in production", "Checked on this branch", "Expected once it ships"]


@pytest.fixture
def fixed(git, commit, tmp_path):
    """
    Make a slow route quick, with traces of the slow one.

    Parameters
    ----------
    git, commit : collections.abc.Callable
        The repo, and what makes commits in it.
    tmp_path : pathlib.Path
        Where the traces go.

    Returns
    -------
    collections.abc.Callable
        Draws the route's function with the proof it is given, in a form.
    """
    manifest = '{"name": "shop", "scripts": {"start": "node ."}, "dependencies": {"express": "5", "pg": "8"}}'
    commit("slow", {"package.json": manifest, "src/orders.ts": SLOW, ".whorl/config.toml": '[budgets]\n"/orders" = "1 s"\n'})
    sql = {"kind": 3, "db__system": "postgresql", "db__statement": "SELECT price FROM items WHERE sku = $1"}
    asked = [span("GET", "a", ms=2000, kind=2, http__request__method="GET", http__route="/orders")]
    asked += [span("query", f"q{at}", "a", ms=40, start=NOW + at * 45 * 10**6, **sql) for at in range(41)]
    traces = str(write_traces(tmp_path / "traces.jsonl", *asked))
    assert main(["ingest", "otel", traces, "--repo", str(git.root)]) == 0
    commit("quick", {"src/orders.ts": FAST})
    return lambda proof, form="", file="": answer(git.root, "HEAD~1", Wanted("listOrders()", form, file, {}, proof))


def test_what_production_shows_is_about_the_code_before(fixed):
    said = fixed({"private": True, "checked": CHECKED, "expected": EXPECTED})
    measured, checked, expected = re.search(f"{COLUMNS[0]}: (.*) {COLUMNS[1]}: (.*) {COLUMNS[2]}: (.*)", said).groups()
    assert "1.9 s. 95 of 100 times, GET /orders takes this long or less, against a budget of 1.0 s." in measured
    assert "ran 41 times and took 1.8 s of 2.0 s" in measured
    assert checked == (
        "one list of 41 orders, 20 runs each. Time to list them: 1,840 ms before, 71 ms after; The list itself: identical."
    )
    assert expected == f"An estimate, not measured. about 0.3 s. {EXPECTED['why']}"


def test_a_public_repo_shows_no_number_of_production(fixed):
    for proof in ({"checked": CHECKED}, {"checked": CHECKED, "private": False}):
        said = fixed(proof)
        assert f"{COLUMNS[0]}: Left out." in said and f"{COLUMNS[2]}: An estimate, not measured. There is no estimate." in said
        assert "2.0 s" not in said and "41 times" not in said


def test_nothing_known_is_no_column(fixed):
    assert COLUMNS[0] not in fixed({"private": False})
    assert COLUMNS[0] not in fixed(None)


def test_the_columns_are_in_the_png_and_below_mermaid(fixed, tmp_path):
    proof, places = {"private": True, "checked": CHECKED, "expected": EXPECTED}, [tmp_path / name for name in ("a.png", "b.png", "c.png")]
    for place in places[:2]:
        fixed(proof, "png", str(place))
    fixed(None, "png", str(places[2]))
    one, two, bare = (place.read_bytes() for place in places)
    assert one == two and int.from_bytes(one[20:24]) > int.from_bytes(bare[20:24]) + 200
    lines = fixed(proof, "mermaid").splitlines()
    end = lines.index("```")
    assert [line.split(":**")[0] for line in lines[end + 1 : end + 4]] == [f"- **{title}" for title in COLUMNS]


def test_the_command_says_what_is_wrong_with_the_file(fixed, tmp_path, monkeypatch, capsys, git):
    monkeypatch.chdir(git.root)
    file = tmp_path / "proof.json"
    file.write_text(json.dumps({"expected": {"says": "about 0.3 s"}}))
    assert main(["draw", "listOrders()", "--compare", "HEAD~1", "--proof", str(file)]) == 1
    assert "why" in capsys.readouterr().err
    file.write_text(json.dumps({"checked": CHECKED}))
    assert main(["draw", "listOrders()", "--compare", "HEAD~1", "--proof", str(file)]) == 0
    assert COLUMNS[1] in capsys.readouterr().out
