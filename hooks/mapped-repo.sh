#!/usr/bin/env bash
# Shared by the hooks that ask "whorl hook". Source it with $0 being the hook: it reads the hook's input into $input, and
# ends the hook without a word unless Whorl may speak. That takes jq, the "auto_refresh" option not being off, and a repo
# with a map: one that was never mapped is left alone. A hook that must run whatever the option says sets always=1 first. Bash 3.2 compatible.

[ -n "${always:-}" ] || [ "${CLAUDE_PLUGIN_OPTION_AUTO_REFRESH:-true}" != false ] || exit 0

case $0 in */*) here=$(cd "${0%/*}" && pwd) ;; *) here=$(pwd) ;; esac

input=$(cat) || exit 0

# field PATH: a text in the input, such as .cwd. Empty when it isn't there.
field() { printf '%s' "$input" | jq -r "$1 // empty" 2>/dev/null; }

# need_map FOLDER: end the hook unless the folder is in a repo with a map.
need_map() {
  local root
  root=$(git -C "$1" rev-parse --show-toplevel 2>/dev/null) || exit 0
  [ -f "$root/.whorl/graph.db" ] || exit 0
}

# ask MOMENT: print Whorl's answer. A failure says nothing, since a hook must never get in the way.
ask() { printf '%s' "$input" | "$here/../engine/whorl" hook "$1" 2>/dev/null || true; }
