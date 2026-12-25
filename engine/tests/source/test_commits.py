"""What git is asked about the commit a repo is at."""

from whorl_core.source.commits import describe, is_edited, is_midway, newest_commit


def test_a_repo_with_no_commit_is_at_none(git):
    assert newest_commit(git.root) is None


def test_a_commit_is_described_with_what_came_since_the_last_one(git, write):
    write({"a.ts": "a"})
    git("add", ".")
    git("commit", "-m", "One")
    first = newest_commit(git.root)
    write({"b.ts": "b", "c.ts": "c"})
    git("add", ".")
    git("commit", "-m", "Two: ✓", "-m", "More words")
    git("commit", "-m", "Three", "--allow-empty")
    git("checkout", "-b", "fix/it")
    about = describe(git.root, newest_commit(git.root), first)
    assert about.pop("at") > 1e9
    assert about == {"id": newest_commit(git.root), "title": "Three", "branch": "fix/it", "files": 2, "commits": 2}
    git("checkout", "--detach")
    assert describe(git.root, first, "0" * 40).keys() == {"id", "title", "at"}


def test_an_edit_counts_but_not_what_whorl_writes(git, write):
    write({"a.ts": "a", ".whorl/config.toml": ""})
    git("add", "a.ts")
    git("commit", "-m", "x")
    assert not is_edited(git.root)
    write({"b.ts": "b"})
    assert is_edited(git.root)


def test_a_rebase_that_stopped_is_midway(git, write):
    for text in "ab":
        write({"a.ts": text})
        git("add", ".")
        git("commit", "-m", text)
    assert not is_midway(git.root)
    git("-c", "sequence.editor=sed -i.bak s/^pick/edit/", "rebase", "-i", "HEAD~1")
    assert is_midway(git.root)
