"""``whorl open``, in a fresh repo and on a map."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
WHORL = ROOT / "engine" / "whorl"
SHOPFRONT = ROOT / "fixtures" / "shopfront"


@pytest.fixture
def repo(tmp_path):
    """
    Make an empty repo whose path has a space in it, as many do.

    Parameters
    ----------
    tmp_path : pathlib.Path
        A folder pytest makes for the test.

    Returns
    -------
    pathlib.Path
        The repo's folder.
    """
    (tmp_path / "my app").mkdir()
    return tmp_path / "my app"


@pytest.fixture
def whorl(repo, tmp_path):
    """
    Make a function that runs ``whorl open`` in the repo.

    Parameters
    ----------
    repo : pathlib.Path
        The repo to run it in.
    tmp_path : pathlib.Path
        A folder pytest makes for the test.

    Returns
    -------
    callable
        Takes the command's arguments, and ``env`` for more environment variables. Returns the finished process, with
        what the browser was given in ``opened``, or None when no browser was started.

    Notes
    -----
    A small script stands in for the browser and writes down what it was given.
    """
    seen = tmp_path / "opened"
    browser = tmp_path / "browser"
    browser.write_text(f'#!/bin/sh\nprintf "%s" "$1" > "{seen}"\n')
    browser.chmod(0o755)

    def run(*args, env=None):
        """
        Run ``whorl open`` and collect what the browser was given.

        Parameters
        ----------
        *args
            The command's arguments.
        env : dict, optional
            More environment variables.

        Returns
        -------
        subprocess.CompletedProcess
            The finished process, with ``opened`` added.
        """
        done = subprocess.run([WHORL, "open", *args], cwd=repo, capture_output=True, text=True,
                              env={**os.environ, "WHORL_OPENER": str(browser), **(env or {})})
        done.opened = seen.read_text() if seen.exists() else None
        return done

    return run


def data(repo):
    """
    Read the data the page was given.

    Parameters
    ----------
    repo : pathlib.Path
        The repo ``whorl open`` ran in.

    Returns
    -------
    dict
        The graph and the findings, and ``at`` when the page starts somewhere.
    """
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
    """
    Give the repo a map of its own, for an app called Mine.

    Parameters
    ----------
    repo : pathlib.Path
        The repo.
    """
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
