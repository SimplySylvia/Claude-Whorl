"""Reading a whole repo, and reading only what changed after that."""

import os
import time

import pytest

from whorl_core import packages
from whorl_core.source import scan as scanning
from whorl_core.source.cache import OWN
from whorl_core.source.files import code_files
from whorl_core.source.scan import read_file, scan


@pytest.fixture(autouse=True)
def own_cache(monkeypatch, tmp_path, plugin_data):
    """
    Give each test an empty cache, with the packages already there.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        Puts the setting back afterwards.
    tmp_path : pathlib.Path
        A folder pytest makes for the test.
    plugin_data : pathlib.Path
        The folder with the packages.
    """
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(scanning, "ready", lambda *_: None)


def test_only_a_changed_file_is_read_again(git):
    (git.root / "a.ts").write_text("function a() {}")
    (git.root / "b.ts").write_text("function b() {}")
    first = scan(git.root, print)
    assert (list(first), first.fresh) == (["a.ts", "b.ts"], 2)
    again = scan(git.root, print)
    assert (again, again.fresh) == (first, 0)
    (git.root / "b.ts").write_text("function c() {}")
    second = scan(git.root, print)
    assert (list(second["b.ts"]["functions"]), second.fresh) == (["<file>", "c"], 1)
    (git.root / "b.ts").write_text("function b() {}")
    back = scan(git.root, print)
    assert (back, back.fresh) == (first, 0)


def test_what_an_older_whorl_read_goes_away_after_a_while(git, tmp_path):
    facts = tmp_path / "data" / "facts"
    for name, days in (("v1.old", 20), ("v2.used", 20), ("v3.new", 1)):
        (facts / name / "ab").mkdir(parents=True)
        (facts / name / "ab" / "c.ts.json").write_text("{}")
        then = time.time() - days * 86400
        os.utime(facts / name / "ab", (then, then))
        os.utime(facts / name, (then, then))
    os.utime(facts / "v2.used" / "ab")  # something was added
    (git.root / "a.ts").write_text("function a() {}")
    scan(git.root, print)
    assert {folder.name for folder in facts.iterdir()} == {"v2.used", "v3.new", OWN}


def test_facts_from_the_cache_are_in_the_same_order(git):
    (git.root / "a.ts").write_text("function z() {}\nfunction a() {}")
    fresh, kept = (str(scan(git.root, print)) for _ in range(2))
    assert fresh == kept


def test_a_damaged_copy_is_read_again(git, tmp_path):
    (git.root / "a.ts").write_text("function a() {}")
    first = scan(git.root, print)
    [kept] = (tmp_path / "data" / "facts").rglob("*.json")
    kept.write_text("{")
    for fresh in (1, 0):
        again = scan(git.root, print)
        assert (again, again.fresh) == (first, fresh)


def test_a_file_saved_while_it_is_read_is_not_kept_under_the_old_hash(git, tmp_path):
    (git.root / "a.ts").write_text("function a() {}")
    listed = code_files(git.root)["a.ts"]
    (git.root / "a.ts").write_text("function b() {}")
    assert "b" in read_file((str(git.root), "a.ts", listed))["functions"]
    assert not list((tmp_path / "data").rglob("*.json"))


def test_a_file_that_goes_while_it_is_read_counts_as_empty(git):
    assert list(read_file((str(git.root), "gone.ts", "0" * 40))["functions"]) == ["<file>"]


def test_many_files_give_the_same_facts_as_one_by_one(git, monkeypatch, plugin_data):
    # The real ready, and the folder with the packages: on macOS another process starts afresh and has to find both.
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(plugin_data))
    monkeypatch.setattr(scanning, "ready", packages.ready)
    for i in range(12):
        (git.root / f"f{i}.ts").write_text(f"function f{i}() {{ g{i}() }}")
    jobs = [(str(git.root), path, blob) for path, blob in code_files(git.root).items()]
    one_by_one = [read_file(job) for job in jobs]
    monkeypatch.setattr(scanning, "MANY", 1)
    assert scanning._read_all(jobs) == one_by_one
