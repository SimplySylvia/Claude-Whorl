#!/usr/bin/env bash
# SessionStart hook: tell Claude in one line that the repo has a map.
#
# hooks.json runs it twice. As it is, it only recalls the last look at the map, because the person's first message waits for
# it. With "look" it runs in the background, and remembers which findings there are before anything is edited.
# Bash 3.2 compatible.
set -uo pipefail
# shellcheck source=hooks/mapped-repo.sh
. "${BASH_SOURCE[0]%/*}/mapped-repo.sh"

need_map "$(field .cwd)"
ask "${1:-start}"
exit 0
