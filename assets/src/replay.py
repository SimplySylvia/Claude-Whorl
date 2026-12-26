#!/usr/bin/env python3
"""Walk through a repo's commits and check that every map is the same, byte for byte, as one made from nothing."""

import argparse
import hashlib
import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WHORL = Path(__file__).resolve().parents[2] / "engine" / "whorl"
WALKS = ("nothing", "forwards", "backwards", "random")
"""``nothing`` throws the map away before each commit. The others bring the last one up to date."""


def git(repo, *words):
    """
    Run git in a repo.

    Parameters
    ----------
    repo : pathlib.Path
        The repo.
    *words : str
        The words after ``git``.

    Returns
    -------
    str
        What it prints.
    """
    done = subprocess.run(["git", "-C", str(repo), *words], check=True, capture_output=True, text=True, encoding="utf-8")
    return done.stdout.strip()


def order(walk, commits):
    """
    Put the commits in the order of a walk.

    Parameters
    ----------
    walk : str
        One of `WALKS`.
    commits : list of str
        The commits, the oldest first.

    Returns
    -------
    list of str
        The commits. The random order is the same each time.
    """
    if walk == "backwards":
        return commits[::-1]
    return random.Random(1).sample(commits, len(commits)) if walk == "random" else commits


def take(walk, repo, commits, scratch):
    """
    Map every commit in a copy of the repo.

    Parameters
    ----------
    walk : str
        One of `WALKS`.
    repo : pathlib.Path
        The repo. It is left as it is.
    commits : list of str
        The commits, the oldest first.
    scratch : pathlib.Path
        A folder that goes away.

    Returns
    -------
    dict of str to tuple of (str, str)
        By commit, a hash of graph.json and one of findings.json. ``none`` for a commit with nothing to map.
    """
    copy, maps = scratch / walk / "repo", {}
    copy.parent.mkdir()
    subprocess.run(["git", "clone", "--quiet", "--shared", "--no-checkout", str(repo), str(copy)], check=True)
    files = [copy / ".whorl" / name for name in ("graph.json", "findings.json")]
    places = copy / ".whorl" / "layout.json"  # where boxes stood before is kept on purpose, and no part of these commits
    for number, commit in enumerate(order(walk, commits), 1):
        git(copy, "checkout", "--quiet", "--force", "--detach", commit)
        for file in [*files, places, *((copy / ".whorl").glob("graph.db*") if walk == "nothing" else ())]:
            file.unlink(missing_ok=True)
        done = subprocess.run(["sh", str(WHORL), "export"], cwd=copy, capture_output=True, text=True, encoding="utf-8")
        if done.returncode and "no TypeScript" not in done.stderr:
            raise SystemExit(f"{walk}, {commit}: {done.stderr}")
        maps[commit] = tuple(hashlib.sha256(file.read_bytes()).hexdigest() if file.exists() else "none" for file in files)
        if number % 50 == 0:
            print(f"  {walk}: {number} of {len(commits)}", flush=True)
    return maps


def main():
    """
    Take the four walks at the same time and compare them.

    Returns
    -------
    int
        1 when a map differs, else 0.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="a repo with TypeScript code and enough history")
    parser.add_argument("--commits", type=int, default=200, help="how many, back from the current one (default: 200)")
    args = parser.parse_args()
    listed = git(args.repo, "rev-list", "--first-parent", f"--max-count={args.commits}", "HEAD").split()
    if len(listed) < args.commits:
        print(f"replay: {args.repo} has only {len(listed)} commits", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(len(WALKS)) as pool:
        os.environ.setdefault("CLAUDE_PLUGIN_DATA", str(Path(folder) / "data"))
        went = [pool.submit(take, walk, args.repo.resolve(), listed[::-1], Path(folder)) for walk in WALKS]
        made, *others = [one.result() for one in went]
    wrong = [f"{walk}: {commit}" for walk, maps in zip(WALKS[1:], others, strict=True) for commit in maps if maps[commit] != made[commit]]
    print(*wrong, sep="\n", end="\n" if wrong else "")
    print(f"{len(made)} commits, {len(set(made.values()))} different maps, {len(wrong)} of {len(others) * len(made)} updates differ")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
