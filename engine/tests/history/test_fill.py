"""What is kept of past commits turns the newest map into exactly the older ones."""

import json
import subprocess

import pytest
from rebuild import apply, read_change, read_stops

from whorl_core.export.graph import build_graph
from whorl_core.history.changes import Taken
from whorl_core.history.fill import Busy, _alone, fill
from whorl_core.rules.run import check
from whorl_core.store.update import update
from whorl_core.system.places import read_places

LOOP = "export function wait(done) {\n  while (true) {\n    log(1)\n  }\n}\n"
SUM = "import { add } from './add'\nexport function sum(list) {\n  for (const one of list) add(one)\n  return tidy(list)\n}\n"
ADD = "export function add(one) {\n  if (one) save(one)\n  return check(one)\n}\n"


@pytest.fixture
def commit(git, write):
    """
    Make commits in the test's repo.

    Parameters
    ----------
    git, write : collections.abc.Callable
        The repo, and what writes files in it.

    Returns
    -------
    collections.abc.Callable
        Takes a title and what each file holds.
    """

    def run(title, files):
        """
        Make one.

        Parameters
        ----------
        title : str
            Its title.
        files : dict of str to (str or None)
            As `write` takes them.
        """
        write(files)
        git("add", "--all")
        git("commit", "--quiet", "--message", title)

    return run


def filled(root, most=300):
    """
    Fill in the history.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.
    most : int, optional
        How many commits to go back.

    Returns
    -------
    made : int
        How many commits were mapped.
    stops : list of dict
        The commits, the newest first.
    start : str
        Why there are no more.
    """
    told = list(fill(root, most))
    return len(told) - 1, read_stops(root)["stops"], told[-1][2]


def mapped(root):
    """
    Map the files on disk.

    Parameters
    ----------
    root : pathlib.Path
        The top of the repo.

    Returns
    -------
    dict
        The map, as `rebuild.apply` takes it.
    """
    db = update(root, print).db
    taken = Taken(build_graph(db, root), check(db))
    db.close()
    return {"rest": taken.rest, "pictures": taken.pictures, "findings": taken.findings, "files": taken.files}


def check_all(git, stops):
    """
    Check every map that can be made from what is kept against one of the files themselves.

    Parameters
    ----------
    git : collections.abc.Callable
        The repo.
    stops : list of dict
        The commits.
    """
    git("checkout", "--quiet", stops[0]["id"])
    now = mapped(git.root)
    for stop in stops[1:]:
        git("checkout", "--quiet", stop["id"])
        real = mapped(git.root)
        if stop.get("same"):
            now["rest"] = real["rest"]
        else:
            now = apply(now, read_change(git.root, stop["id"]))
        for part in now:
            assert json.dumps(now[part]) == json.dumps(real[part]), (stop["title"], part)


def test_every_older_map_is_the_one_its_files_give(git, commit):
    shop = '{"name": "shop", "scripts": {"start": "node ."}}'
    commit("start", {"src/add.ts": ADD, "src/sum.ts": SUM, "package.json": shop})
    commit("a loop that never ends", {"src/wait.ts": LOOP})
    commit("words", {"README.md": "Words."})
    commit("move", {"src/wait.ts": None, "src/time/wait.ts": LOOP})
    commit("rename", {"src/sum.ts": SUM.replace("function sum", "function total")})
    commit("mend", {"src/time/wait.ts": LOOP.replace("true", "!done()"), "src/add.ts": None, "src/z.ts": ADD})
    made, stops, start = filled(git.root)
    titles = ["mend", "rename", "move", "words", "a loop that never ends", "start"]
    assert (made, start, [stop["title"] for stop in stops]) == (4, "first", titles)
    assert [stop.get("same", False) for stop in stops] == [False] * 4 + [True, False]
    assert [(stop["came"], stop["went"]) for stop in stops if stop.get("came") or stop.get("went")] == [
        ({}, {"high": 1}), ({"high": 1}, {}),
    ]
    assert [stop["open"].get("high", 0) for stop in stops] == [0, 1, 1, 1, 1, 0]
    kinds = {stop["title"]: sorted(id.partition("-")[0] for id in stop.get("moved", {})) for stop in stops}
    assert kinds == {
        "mend": ["file", "fn"], "rename": ["fn", "lp"], "move": ["file", "fn", "lp"],
        "words": [], "a loop that never ends": [], "start": [],
    }
    check_all(git, stops)


def test_only_what_is_missing_is_made(git, commit):
    commit("one", {"a.ts": ADD})
    commit("two", {"b.ts": ADD})
    assert filled(git.root)[0] == 1
    assert filled(git.root)[0] == 0
    commit("three", {"c.ts": ADD})
    made, stops, _ = filled(git.root)
    assert (made, len(stops)) == (1, 3)
    git("commit", "--quiet", "--amend", "--message", "three again")
    made, stops, _ = filled(git.root)
    assert (made, [stop["title"] for stop in stops]) == (1, ["three again", "two", "one"])
    assert {file.stem for file in (git.root / ".whorl/history").glob("*.js")} == {"stops", "whole", *(stop["id"] for stop in stops[1:])}
    check_all(git, stops)


def test_the_newest_map_is_there_whole(git, commit):
    commit("one", {"a.ts": ADD})
    commit("two", {"b.ts": LOOP})
    commit("words", {"README.md": "Words."})
    filled(git.root)
    empty = {"rest": {}, "pictures": {}, "findings": {}, "files": {}}
    assert json.dumps(apply(empty, read_change(git.root, "whole"))) == json.dumps(mapped(git.root))


def test_a_walk_that_was_stopped_goes_on(git, commit):
    for number in range(5):
        commit(str(number), {f"{number}.ts": ADD})
    walk = fill(git.root)
    assert next(walk) == (2, 5, "filling")
    walk.close()
    assert [stop["title"] for stop in read_stops(git.root)["stops"]] == ["4", "3"]
    commit("5", {"5.ts": ADD})
    walk = fill(git.root)
    next(walk)
    walk.close()  # what lies beyond the gap is still there
    made, stops, _ = filled(git.root)
    assert (made, len(stops)) == (3, 6)
    check_all(git, stops)


def test_other_settings_make_it_all_again(git, commit):
    commit("one", {"a.ts": LOOP})
    commit("two", {"b.ts": ADD})
    assert filled(git.root)[1][1]["open"] == {"high": 1}
    (git.root / ".whorl/config.toml").write_text('[rules]\nWH001 = "off"\n')
    made, stops, _ = filled(git.root)
    assert (made, stops[1]["open"]) == (1, {})


def test_the_repo_itself_is_left_alone(git, commit, write):
    commit("one", {"a.ts": ADD})
    commit("two", {"b.ts": ADD})
    hook = git.root / ".git/hooks/post-checkout"
    hook.write_text("#!/bin/sh\ntouch ran\n")
    hook.chmod(0o755)
    write({"b.ts": LOOP, "new.ts": "export {}"})
    filled(git.root)
    assert (git.root / "b.ts").read_text() == LOOP
    said = subprocess.run(["git", "-C", git.root, "status", "--porcelain"], capture_output=True, text=True).stdout
    assert "ran" not in said and " M b.ts" in said and len(said.splitlines()) == 3
    assert "a.ts" in apply(mapped(git.root), read_change(git.root, read_stops(git.root)["stops"][1]["id"]))["files"]


def test_it_says_where_the_history_starts(git, commit, tmp_path):
    commit("nothing yet", {"README.md": "Words."})
    for number in range(3):
        commit(str(number), {f"{number}.ts": ADD})
    assert filled(git.root)[2] == "no code"
    assert [stop["title"] for stop in read_stops(git.root)["stops"]] == ["2", "1", "0"]
    assert filled(git.root, 2)[2] == "more"
    subprocess.run(["git", "clone", "--quiet", "--depth", "2", git.root.as_uri(), tmp_path / "part"], check=True)
    assert filled(tmp_path / "part")[2] == "shallow"


def test_one_at_a_time(git, commit):
    commit("one", {"a.ts": ADD})
    folder = git.root / ".whorl/history"
    folder.mkdir(parents=True)
    with _alone(folder), pytest.raises(Busy):
        list(fill(git.root))


def test_boxes_that_are_gone_keep_their_place(git, commit):
    web = {"apps/web/package.json": '{"name": "web", "scripts": {"start": "node ."}}', "apps/web/main.ts": ADD}
    old = {"apps/old/package.json": '{"name": "old", "scripts": {"start": "node ."}}', "apps/old/main.ts": ADD}
    commit("both", web | old)
    commit("more", {"apps/web/more.ts": ADD})
    commit("one", dict.fromkeys(old))
    places = git.root / ".whorl/layout.json"
    places.parent.mkdir()
    places.write_text('{"system": {"apps/web/": [3, 2]}}')
    assert read_places(git.root) == {"apps/web/": (3, 2)}
    _, stops, _ = filled(git.root)
    now, stood = mapped(git.root), []
    for stop in stops[1:]:
        now = apply(now, read_change(git.root, stop["id"]))
        stood.append({box["label"]: tuple(box["pos"].values()) for box in now["pictures"]["system"]["nodes"]})
    assert stood[0] == stood[1] and stood[0]["web"] == (3, 2) and "old" in stood[0]
