#!/usr/bin/env bats
# session-start.sh, post-edit.sh, stop-delta.sh and subagent-cite.sh ask Whorl only when it may speak, and pass on nothing but its answer.

load ../helpers

# The hooks run from a scratch plugin, whose whorl writes down how it was called and what it was given.
setup() {
  mkdir -p "$BATS_TEST_TMPDIR/plugin/hooks" "$BATS_TEST_TMPDIR/plugin/engine" "$BATS_TEST_TMPDIR/my app/src" "$BATS_TEST_TMPDIR/my app/.whorl"
  cp "$REPO_ROOT"/hooks/*.sh "$BATS_TEST_TMPDIR/plugin/hooks/"
  export CALLS="$BATS_TEST_TMPDIR/calls"
  printf '#!/bin/sh\nprintf "%%s " "$*" >> "$CALLS"\ncat >> "$CALLS"\necho noise >&2\n[ -z "${FAILS:-}" ] || exit 1\necho answer\n' \
    > "$BATS_TEST_TMPDIR/plugin/engine/whorl"
  chmod +x "$BATS_TEST_TMPDIR/plugin/engine/whorl"
  unset CLAUDE_PLUGIN_OPTION_AUTO_REFRESH
  app="$BATS_TEST_TMPDIR/my app"
  git -C "$app" init -q
  : > "$app/.whorl/graph.db"
}

# hook SCRIPT INPUT [WORD]: run one hook.
hook() { local script=$1 input=$2; shift 2; run "$BATS_TEST_TMPDIR/plugin/hooks/$script" "$@" <<< "$input"; }
edited() { jq -cn --arg cwd "$app" --arg file "$1" '{cwd: $cwd, tool_input: {file_path: $file}}'; }
here() { jq -cn --arg cwd "${1-$app/src}" '{cwd: $cwd}'; }
silent() { [ "$status" -eq 0 ] && [ -z "$output" ] && [ ! -e "$CALLS" ]; }
asked() { [ "$status" -eq 0 ] && [ "$output" = answer ] && [ "$(cat "$CALLS")" = "hook $1 $2" ]; }

@test "each hook asks for its own moment, with all it was given" {
  hook session-start.sh "$(here)"
  asked start "$(here)"
  rm "$CALLS"
  hook session-start.sh "$(here)" look
  asked look "$(here)"
  rm "$CALLS"
  hook stop-delta.sh "$(here)"
  asked stop "$(here)"
  rm "$CALLS"
  hook post-edit.sh "$(edited "$app/src/a b.tsx")"
  asked edit "$(edited "$app/src/a b.tsx")"
  rm "$CALLS"
  hook subagent-cite.sh "$(here)"
  asked cite "$(here)"
}

@test "an edited file with a path from the session's folder is found too" {
  hook post-edit.sh "$(edited src/a.ts)"
  asked edit "$(edited src/a.ts)"
}

@test "an edit of a file that isn't mapped is left alone" {
  for file in "$app/README.md" "$app/src/a.js" ""; do
    hook post-edit.sh "$(edited "$file")"
    silent
  done
}

@test "a repo with no map, a folder with no repo and input it can't read are left alone" {
  rm "$app/.whorl/graph.db"
  for script in session-start.sh stop-delta.sh subagent-cite.sh; do
    for input in "$(here)" "$(here "$BATS_TEST_TMPDIR")" "not json"; do
      hook "$script" "$input"
      silent
    done
  done
  hook post-edit.sh "$(edited "$app/src/a.ts")"
  silent
}

@test "a failure of Whorl is silent" {
  export FAILS=1
  hook stop-delta.sh "$(here)"
  [ "$status" -eq 0 ] && [ -z "$output" ] && [ -e "$CALLS" ]
}

@test "auto_refresh set to false turns them off, but not the check of the Auditor" {
  export CLAUDE_PLUGIN_OPTION_AUTO_REFRESH=false
  hook session-start.sh "$(here)"
  silent
  hook post-edit.sh "$(edited "$app/src/a.ts")"
  silent
  hook stop-delta.sh "$(here)"
  silent
  hook subagent-cite.sh "$(here)"
  asked cite "$(here)"
}
