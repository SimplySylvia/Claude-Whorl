# Hooks

What Whorl does by itself while Claude works. [`hooks.json`](hooks.json) says when each one runs.

| File | When | What it does |
| --- | --- | --- |
| [`post-commit.sh`](post-commit.sh) | after Claude runs a command | Updates the map's page when the repo is at another commit than the one it shows |

A hook here never blocks Claude and never asks it to change code. They run in bash 3.2, which macOS ships, and in Git Bash on Windows.
