#!/usr/bin/env bats
load ../helpers

# assets/src/replay.py, on a scratch repo of three commits.

setup() {
  R="$BATS_TEST_TMPDIR/shop"
  git init -q "$R"
  git -C "$R" config user.name Test
  git -C "$R" config user.email test@example.com
  for n in 1 2 3; do
    printf 'export function f%s() { for (const x of y) g(x) }\nfunction g(x) { return x }\n' "$n" > "$R/a.ts"
    git -C "$R" add a.ts
    git -C "$R" commit -qm "change $n"
  done
}

@test "replay: maps of the same commit are the same, whichever came before" {
  run python3 "$REPO_ROOT/assets/src/replay.py" --commits 3 "$R"
  [ "$status" -eq 0 ]
  [[ "$output" == *"3 commits, 3 different maps, 0 of 9 updates differ"* ]]
}

@test "replay: says so when the repo has too few commits" {
  run python3 "$REPO_ROOT/assets/src/replay.py" --commits 4 "$R"
  [ "$status" -eq 1 ]
  [[ "$output" == *"has only 3 commits"* ]]
}
