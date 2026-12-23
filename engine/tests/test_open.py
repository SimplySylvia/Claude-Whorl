"""`whorl open`, in a fresh repo and on a map."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from whorl_core.open_view import find

ROOT = Path(__file__).resolve().parent.parent.parent
WHORL = ROOT / "engine" / "whorl"
SHOPFRONT = ROOT / "fixtures" / "shopfront"


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "my app").mkdir()  # a space, as many paths have
    return tmp_path / "my app"


@pytest.fixture
def whorl(repo, tmp_path):
    """Runs `whorl open`, with a stand-in for the browser that writes down what it was given."""
    seen = tmp_path / "opened"
    browser = tmp_path / "browser"
    browser.write_text(f'#!/bin/sh\nprintf "%s" "$1" > "{seen}"\n')
    browser.chmod(0o755)

    def run(*args, env=None):
        done = subprocess.run([WHORL, "open", *args], cwd=repo, capture_output=True, text=True,
                              env={**os.environ, "WHORL_OPENER": str(browser), **(env or {})})
        done.opened = seen.read_text() if seen.exists() else None
        return done

    return run


def data(repo):
    text = (repo / ".whorl/view/data.js").read_text()
    return json.loads(text.removeprefix("window.WHORL=").removesuffix(";\n"))


def test_a_fresh_repo_gets_the_sample_and_is_told_so(repo, whorl):
    done = whorl()
    page = repo.resolve() / ".whorl/view/index.html"
    assert done.returncode == 0, done.stderr
    assert "no map yet" in done.stdout and "Shopfront" in done.stdout
    assert done.opened == str(page)
    assert page.read_bytes() == (ROOT / "viewer/dist/index.html").read_bytes()
    assert data(repo)["graph"]["app"]["name"] == "Shopfront"


def test_what_it_writes_stays_out_of_git(repo, whorl):
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    whorl()
    status = subprocess.run(["git", "status", "--porcelain", "-uall"], cwd=repo, capture_output=True, text=True, check=True)
    assert status.stdout.split() == ["??", ".whorl/.gitignore"]


def test_an_existing_gitignore_is_left_alone(repo, whorl):
    (repo / ".whorl").mkdir()
    (repo / ".whorl/.gitignore").write_text("mine\n")
    whorl()
    assert (repo / ".whorl/.gitignore").read_text() == "mine\n"


@pytest.fixture
def mapped(repo):
    shutil.copytree(SHOPFRONT, repo / ".whorl")
    graph = json.loads((repo / ".whorl/graph.json").read_text())
    graph["app"]["name"] = "Mine"
    (repo / ".whorl/graph.json").write_text(json.dumps(graph))


def test_the_repos_own_map_wins_and_sample_asks_for_the_other(repo, whorl, mapped):
    done = whorl()
    assert "no map" not in done.stdout
    assert data(repo)["graph"]["app"]["name"] == "Mine"
    whorl("--sample")
    assert data(repo)["graph"]["app"]["name"] == "Shopfront"


def test_a_broken_map_is_not_opened(repo, whorl, mapped):
    (repo / ".whorl/findings.json").write_text("{")
    done = whorl()
    assert done.returncode == 1 and "findings.json" in done.stderr
    assert done.opened is None and not (repo / ".whorl/view").exists()


@pytest.mark.parametrize("target, at", [
    (["wh-7f3a"], "wh-7f3a"),
    (["f-checkout#charge"], "f-checkout#charge"),
    (["Payment service"], "system#pay"),
    (["payment", "SERVICE"], "system#pay"),
    (["loop"], "lp-charge"),
])
def test_it_starts_at_what_was_named(repo, whorl, target, at):
    done = whorl(*target)
    assert done.returncode == 0, done.stderr
    assert data(repo)["at"] == at and at in done.stdout


def test_an_unclear_name_lists_the_choices(whorl):
    done = whorl("charge")
    assert done.returncode == 1 and "more than one" in done.stderr and "fn-chargeCard" in done.stderr
    assert done.opened is None
    done = whorl("no such thing")
    assert done.returncode == 1 and "nothing on this map" in done.stderr


@pytest.mark.parametrize("opener", ["false", "/no/such/program"])
def test_a_failing_browser_still_says_where_the_page_is(repo, whorl, opener):
    done = whorl(env={"WHORL_OPENER": opener})
    assert done.returncode == 0
    assert f"Open this in a browser: {repo.resolve()}/.whorl/view/index.html" in done.stdout


def test_no_browser_only_writes(whorl):
    done = whorl("--no-browser")
    assert done.returncode == 0 and done.opened is None


def test_find_prefers_an_exact_name():
    graph = {"graphs": [], "nodes": [{"id": "a#1", "label": "Cart"}, {"id": "a#2", "label": "Cart page"}]}
    assert find("cart", graph, {"findings": []}) == ["a#1"]
