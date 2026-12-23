"""Which files whorl reads, and the hash it knows each by."""

import subprocess

import pytest

from whorl_core.source.files import NotARepo, code_files, holds, repo_root


def test_it_lists_code_and_leaves_out_what_git_ignores(git):
    for name in ("a.ts", "b.tsx", "c.mts", "types.d.ts", "d.js", ".env", "dist/out.ts", "new file.ts"):
        (git.root / name).parent.mkdir(exist_ok=True)
        (git.root / name).write_text(name)
    (git.root / ".gitignore").write_text("dist/\n")
    git("add", "a.ts", "b.tsx", "types.d.ts")
    assert list(code_files(git.root)) == ["a.ts", "b.tsx", "c.mts", "new file.ts"]


def test_a_hash_is_of_what_the_file_holds_now(git):
    for name in ("same.ts", "edited.ts", "deleted.ts"):
        (git.root / name).write_text("let a = 1\n")
    git("add", ".")
    git("commit", "-m", "x")
    (git.root / "edited.ts").write_text("let a = 2\n")
    (git.root / "deleted.ts").unlink()
    found = code_files(git.root)
    assert list(found) == ["edited.ts", "same.ts"]
    assert holds(b"let a = 1\n", found["same.ts"]) and holds(b"let a = 2\n", found["edited.ts"])


def test_a_link_is_left_out(git):
    (git.root / "real.ts").write_text("1")
    try:
        (git.root / "link.ts").symlink_to("real.ts")
        (git.root / "loose.ts").symlink_to("real.ts")
    except OSError:
        pytest.skip("this machine doesn't allow links")
    git("add", "real.ts", "link.ts")
    assert list(code_files(git.root)) == ["real.ts"]


def test_a_name_in_another_script_is_read_as_it_is(git):
    (git.root / "crème.ts").write_text("1")
    (git.root / "naïve.ts").write_text("2")
    git("add", "crème.ts")
    assert list(code_files(git.root)) == ["crème.ts", "naïve.ts"]


def test_the_root_is_found_from_a_folder_inside(git):
    (git.root / "src").mkdir()
    assert repo_root(git.root / "src").resolve() == git.root


def test_a_folder_outside_git_is_named_as_the_problem(tmp_path):
    with pytest.raises(NotARepo, match="not a git repository"):
        repo_root(tmp_path)


def test_git_and_whorl_agree_on_windows_line_ends(git):
    (git.root / "a.ts").write_bytes(b"1\r\n2\r\n")
    git("config", "core.autocrlf", "true")
    git("add", "a.ts")
    blob = subprocess.run(["git", "-C", git.root, "rev-parse", ":a.ts"], capture_output=True, text=True).stdout.strip()
    assert code_files(git.root) == {"a.ts": blob} and holds(b"1\r\n2\r\n", blob)
