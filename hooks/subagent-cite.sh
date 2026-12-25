#!/usr/bin/env bash
# SubagentStop hook for the Auditor: send it back once when its report names a finding or a box that isn't on the map, or
# says something without naming one.
#
# Only the Auditor is held, never the person's own turn, and never twice. The "auto_refresh" option doesn't turn it off,
# since the check belongs to /whorl:audit, which the person started. Bash 3.2 compatible.
set -uo pipefail
# shellcheck disable=SC2034 # mapped-repo.sh reads it
always=1
# shellcheck source=hooks/mapped-repo.sh
. "${BASH_SOURCE[0]%/*}/mapped-repo.sh"

need_map "$(field .cwd)"
ask cite
exit 0
