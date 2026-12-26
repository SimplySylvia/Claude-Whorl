"""The small Python shop in ``fixtures/orders``: what Whorl says about it, and that it says the same each time."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from whorl_core.export.make import make_map

ROOT = Path(__file__).resolve().parents[3]
"""Whorl's own repo."""

SHOP = ROOT / "fixtures" / "orders"

MARKED = re.compile(r"# (WH\d{3}[a-z]?)$")
"""How a line of the shop says that a rule has to find it."""


@pytest.fixture
def shop(git):
    """
    Put the shop in a repo of its own.

    Parameters
    ----------
    git : collections.abc.Callable
        The repo.

    Returns
    -------
    pathlib.Path
        Its folder.
    """
    shutil.copytree(SHOP, git.root, dirs_exist_ok=True)
    git("add", "-A")
    git("commit", "-qm", "the shop")
    return git.root


@pytest.fixture
def mapped(shop):
    """
    Map the shop.

    Parameters
    ----------
    shop : pathlib.Path
        Its folder.

    Returns
    -------
    tuple of (dict, dict)
        The map and the findings.
    """
    return make_map(shop, print)


def test_every_marked_line_has_its_finding_and_no_other_line_has_one(mapped):
    marked = set()
    for file in SHOP.rglob("*.py"):
        for number, line in enumerate(file.read_text().splitlines(), 1):
            if found := MARKED.search(line):
                marked.add((found[1], f"{file.relative_to(SHOP).as_posix()}:{number}"))
    assert len(marked) == 4
    assert {(finding["rule"], finding["at"]) for finding in mapped[1]["findings"]} == marked


def test_its_flows_start_where_work_enters(mapped):
    assert [picture["title"] for picture in mapped[0]["graphs"] if picture.get("kind") == "flow"] == [
        "GET /api/orders", "GET /api/orders/named", "GET /api/orders/{number}", "POST /api/orders/{number}/pay", "GET /health",
        "GET /orders", "ANY /orders/<int:number>/pay", "orders.charge", "orders.tell", "orders.tidy", "tidy() · 3600.0",
    ]  # fmt: skip


def test_its_apps_lead_to_what_they_use_and_to_each_other(mapped):
    graph, _ = mapped
    labels = {box["id"]: box["label"] for box in graph["nodes"] if box["id"].startswith("system#")}
    wires = {(labels[wire["from"]], labels[wire["to"]], wire["kind"]) for wire in graph["edges"] if wire["from"] in labels}
    queues = {("orders.charge", "api"), ("orders.tidy", "api"), ("orders.tell", "api")}
    assert {(start, end) for start, end, way in wires if way == "subscribes"} == queues
    assert {wire for wire in wires if wire[2] != "subscribes"} == {
        ("admin", "api", "http_call"), ("admin", "PostgreSQL", "reads"),
        ("api", "PostgreSQL", "reads"), ("api", "Redis", "writes"), ("api", "Stripe", "http_call"),
        ("api", "orders.charge", "emits"), ("api", "orders.tidy", "emits"),
    }  # fmt: skip


def test_its_map_is_the_same_whichever_commit_came_before(shop, git):
    tasks = shop / "api" / "app" / "tasks.py"
    changes = [
        lambda: tasks.write_text("# Moved down by a line.\n" + tasks.read_text()),
        lambda: (shop / "admin" / "shop" / "views.py").rename(shop / "admin" / "shop" / "pages.py"),
        lambda: tasks.unlink(),
    ]
    for number, change in enumerate(changes):
        change()
        git("add", "-A")
        git("commit", "-qm", f"change {number}")
    script = ROOT / "assets" / "src" / "replay.py"
    done = subprocess.run([sys.executable, str(script), "--commits", "4", str(shop)], capture_output=True, text=True)
    assert (done.returncode, done.stdout) == (0, "4 commits, 4 different maps, 0 of 12 updates differ\n"), done.stderr
