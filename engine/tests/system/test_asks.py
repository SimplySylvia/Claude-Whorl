"""Which apps ask each other in a circle, and where that is shown."""

import json

import pytest

from whorl_core.export.graph import build_graph
from whorl_core.mapfile.graph_links import GraphLinks
from whorl_core.rules import wh014
from whorl_core.store.update import update


def app(name, asks=(), extra=""):
    """
    Write an app with one route, which asks others.

    Parameters
    ----------
    name : str
        The app.
    asks : iterable of str, optional
        The apps it asks.
    extra : str, optional
        More code.

    Returns
    -------
    dict of str to str
        What each file holds, by path.
    """
    calls = "; ".join(f"await fetch(`${{process.env.{other.upper()}_URL}}/{other}/state`)" for other in asks)
    code = f"import express from 'express'\nconst app = express()\napp.get('/{name}/state', async (req, res) => {{ {calls}; res.json(1) }})\n"
    package = {"name": name, "scripts": {"start": "node main.js"}, "dependencies": {"express": "^5.1.0", "bullmq": "^5.0.0"}}
    return {f"apps/{name}/package.json": json.dumps(package), f"apps/{name}/main.ts": code + extra}


@pytest.fixture
def circles(git, write):
    """
    Find the circles in some apps.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes what each file holds. Gives the whole map, and what each finding says of its way.
    """

    def run(files):
        """
        Map the apps.

        Parameters
        ----------
        files : dict of str to str
            What each file holds, by path.

        Returns
        -------
        graph : dict
            As graph.json holds it.
        ways : list of list of str
            The words of each step, for each circle.
        """
        write({"package.json": '{"name": "shop", "workspaces": ["apps/*"]}', **files})
        db = update(git.root, print).db
        graph, ways = build_graph(db, git.root), [[words for _, words in hit.path] for hit in wh014.RULE.hits(db)]
        db.close()
        return graph, ways

    return run


def test_three_apps_in_a_circle_have_a_picture_that_each_opens(circles):
    graph, ways = circles({**app("a", ["b"]), **app("b", ["c"]), **app("c", ["a"]), **app("d", ["a"])})
    assert ways == [[
        "a asks b for GET /b/state (apps/a/main.ts:3)", "b asks c for GET /c/state (apps/b/main.ts:3)", "c asks a for GET /a/state (apps/c/main.ts:3)",
    ]]
    [picture] = [one for one in graph["graphs"] if one["title"] == "a, b and c"]
    opening = [box["label"] for box in graph["nodes"] if box["id"].startswith("system#") and picture["id"] in box.get("opens", ())]
    assert sorted(opening) == ["a", "b", "c"]
    assert not GraphLinks(graph).check()


def test_an_answer_through_a_queue_is_no_circle(circles):
    sends = "import { Queue } from 'bullmq'\nnew Queue('back').add('x', {})\n"
    takes = "import { Worker } from 'bullmq'\nnew Worker('back', async () => {})\n"
    assert circles({**app("a", ["b"], takes), **app("b", [], sends)})[1] == []


def test_a_circle_goes_when_one_request_does(circles):
    assert len(circles({**app("a", ["b"]), **app("b", ["a"])})[1]) == 1
    assert circles(app("b"))[1] == []
