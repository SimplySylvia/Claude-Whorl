#!/usr/bin/env bats
# hooks/post-commit.sh updates the page only when the repo is at a commit the page doesn't show.

load ../helpers

# The hook runs from a scratch plugin, whose whorl only writes down how it was called.
setup() {
  mkdir -p "$BATS_TEST_TMPDIR/plugin/hooks" "$BATS_TEST_TMPDIR/plugin/engine" "$BATS_TEST_TMPDIR/my app/src"
  cp "$REPO_ROOT/hooks/post-commit.sh" "$BATS_TEST_TMPDIR/plugin/hooks/"
  export CALLS="$BATS_TEST_TMPDIR/calls"
  printf '#!/bin/sh\necho noise\nprintf "%%s\\n" "$*" >> "$CALLS"\nexit "${FAILS:-0}"\n' > "$BATS_TEST_TMPDIR/plugin/engine/whorl"
  chmod +x "$BATS_TEST_TMPDIR/plugin/engine/whorl"
  unset CLAUDE_PROJECT_DIR CLAUDE_PLUGIN_OPTION_AUTO_REFRESH
  app="$BATS_TEST_TMPDIR/my app"
  git -C "$app" init -q
  commit one
  mkdir -p "$app/.whorl/view"
  shows "$(git -C "$app" rev-parse HEAD)"
}

commit() { git -C "$app" -c user.name=T -c user.email=t@example.com -c commit.gpgsign=false commit -q --allow-empty -m "$1"; }
shows() { printf 'window.WHORL_NEWEST={"number":1,"commit":"%s"};\n' "$1" > "$app/.whorl/view/newest.js"; }
hook() { run "$BATS_TEST_TMPDIR/plugin/hooks/post-commit.sh" <<< "{\"cwd\": \"${1-$app}\"}"; }
quiet() { [ "$status" -eq 0 ] && [ -z "$output" ]; }

@test "after a commit it updates the page, and says nothing" {
  commit two
  hook "$app/src"
  quiet
  [ "$(cat "$CALLS")" = "watch --once $(git -C "$app" rev-parse --show-toplevel)" ]
}

@test "with no new commit it does nothing" {
  hook
  quiet
  [ ! -e "$CALLS" ]
}

@test "a repo with no page, a folder with no repo and a gone folder are left alone" {
  commit two
  rm "$app/.whorl/view/newest.js"
  for folder in "$app" "$BATS_TEST_TMPDIR" "$BATS_TEST_TMPDIR/gone"; do
    hook "$folder"
    quiet
  done
  [ ! -e "$CALLS" ]
}

@test "a failed update is no failure of the hook" {
  commit two
  FAILS=1 hook
  quiet
  [ -e "$CALLS" ]
}

@test "input it can't read falls back to the session's folder" {
  commit two
  export CLAUDE_PROJECT_DIR="$app"
  run "$BATS_TEST_TMPDIR/plugin/hooks/post-commit.sh" <<< "not json"
  quiet
  [ -e "$CALLS" ]
}

@test "auto_refresh set to false turns it off" {
  commit two
  CLAUDE_PLUGIN_OPTION_AUTO_REFRESH=false hook
  quiet
  [ ! -e "$CALLS" ]
}
