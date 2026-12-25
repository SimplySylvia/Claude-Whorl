"""``write_view`` gives an open page only what changed, in a form that adds up to the whole map."""

import copy
import json

import pytest
from tiny_map import FINDINGS, GRAPH

from whorl_core.page import stops
from whorl_core.page.write import write_view


def read(path):
    """
    Read a script that sets one value.

    Parameters
    ----------
    path : pathlib.Path
        The script.

    Returns
    -------
    object
        The value.
    """
    return json.loads(path.read_text().partition("=")[2].removesuffix(";\n"))


@pytest.fixture
def show(tmp_path):
    """
    Give the page maps.

    Parameters
    ----------
    tmp_path : pathlib.Path
        A folder pytest makes for the test.

    Returns
    -------
    collections.abc.Callable
        Takes a graph, findings and a commit's hash. Gives what newest.js then says. Its ``view`` is the page's folder.
    """

    def run(graph, findings, commit=None):
        """
        Write the page.

        Parameters
        ----------
        graph, findings : dict
            The map.
        commit : str, optional
            The commit it is of.

        Returns
        -------
        dict
            What newest.js says.
        """
        write_view(tmp_path / ".whorl", graph, findings, commit=commit and {"id": commit, "title": "x", "at": 1})
        return read(run.view / "newest.js")

    run.view = tmp_path / ".whorl" / "view"
    return run


def test_the_first_map_is_stop_one_and_the_same_map_again_is_no_new_stop(show):
    graph, findings = GRAPH, FINDINGS
    first = show(graph, findings, "a" * 40)
    assert (first["number"], first["first"], first["commit"]) == (1, 1, "a" * 40)
    assert show(graph, findings, "a" * 40) == first
    assert not list((show.view / "changes").iterdir())
    assert read(show.view / "data.js")["live"]["commit"]["title"] == "x"


def test_a_change_holds_the_pictures_and_files_that_differ_and_no_others(show):
    graph, findings = copy.deepcopy(GRAPH), FINDINGS
    graph["graphs"].append({**graph["graphs"][0], "id": "other", "title": "Other"})
    graph["nodes"].append({"id": "other#a", "kind": "service", "label": "A"})
    graph["sources"] = {"a.ts": {"start_line": 1, "lines": ["a"]}, "b.ts": {"start_line": 1, "lines": ["b"]}}
    show(graph, findings)
    later = copy.deepcopy(graph)
    later["nodes"][-1]["label"] = "Renamed"
    later["sources"] = {"b.ts": graph["sources"]["b.ts"], "c.ts": {"start_line": 1, "lines": ["c"]}}
    assert show(later, findings)["number"] == 2
    change = read(show.view / "changes" / "2.js")
    assert [picture["graph"]["id"] for picture in change["pictures"]] == ["other"]
    assert change["pictures"][0]["nodes"] == [later["nodes"][-1]]
    assert change["sources"] == {"c.ts": later["sources"]["c.ts"]} and change["files"] == ["b.ts", "c.ts"]
    assert change["order"] == [picture["id"] for picture in later["graphs"]]
    assert change["rest"]["graph_rev"] == later["graph_rev"] and change["findings"] == findings


def test_a_commit_that_changes_nothing_on_the_map_still_shows(show):
    show(GRAPH, FINDINGS, "a" * 40)
    assert show(GRAPH, FINDINGS, "b" * 40)["number"] == 2
    change = read(show.view / "changes" / "2.js")
    assert change["commit"]["id"] == "b" * 40 and not change["pictures"]


def test_another_app_makes_an_open_page_load_itself_again(show):
    graph, findings = GRAPH, FINDINGS
    before = show(graph, findings)
    show(graph, findings, "a" * 40)
    now = show({**graph, "app": {"name": "Another"}}, findings)
    assert now["run"] != before["run"] and now["number"] == 1
    assert not list((show.view / "changes").iterdir())


def test_only_the_newest_changes_are_kept(show, monkeypatch):
    monkeypatch.setattr(stops, "MOST", 3)
    for letter in "abcdef":
        newest = show(GRAPH, FINDINGS, letter * 40)
    assert (newest["number"], newest["first"]) == (6, 3)
    assert sorted(file.name for file in (show.view / "changes").iterdir()) == ["4.js", "5.js", "6.js"]


def test_when_writing_fails_the_page_is_remembered_as_it_was(show, monkeypatch):
    show(GRAPH, FINDINGS, "a" * 40)
    with monkeypatch.context() as broken:
        broken.setattr("whorl_core.page.write.remember", lambda *_: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            show(GRAPH, FINDINGS, "b" * 40)
    assert stops.last_commit(show.view) == "a" * 40
