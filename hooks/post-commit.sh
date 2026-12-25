#!/usr/bin/env bash
# PostToolUse hook for Bash: when the repo is at another commit than the one the map's page shows, update the page.
#
# It looks at the repo and not at the command, since a commit can come from a script, a merge or a pull. It says nothing,
# runs in the background ("async" in hooks.json) and always exits 0. A repo whose map was never opened has no page, and is
# left alone. The "auto_refresh" option turns it off. Bash 3.2 compatible.
set -uo pipefail

[ "${CLAUDE_PLUGIN_OPTION_AUTO_REFRESH:-true}" != false ] || exit 0

case $0 in */*) here=$(cd "${0%/*}" && pwd) ;; *) here=$(pwd) ;; esac

# The command may have run in another repo than the session's. Without jq, or a folder in the input, take the session's.
cwd=$(jq -r '.cwd // empty' 2>/dev/null) || cwd=
[ -n "$cwd" ] || cwd=${CLAUDE_PROJECT_DIR:-$(pwd)}

root=$(git -C "$cwd" rev-parse --show-toplevel 2>/dev/null) || exit 0
newest="$root/.whorl/view/newest.js"
[ -f "$newest" ] || exit 0
commit=$(git -C "$root" rev-parse --verify --quiet HEAD) || exit 0
! grep -qF "\"$commit\"" "$newest" || exit 0

"$here/../engine/whorl" watch --once "$root" >/dev/null 2>&1
exit 0
