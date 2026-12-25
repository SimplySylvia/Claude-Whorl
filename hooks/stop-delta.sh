#!/usr/bin/env bash
# Stop hook: tell the person which findings are new and which are gone since the session started.
#
# It speaks only when that changed since it last spoke. The turn always ends: the answer is a message to the person, and
# holds no "decision" and nothing for Claude. Bash 3.2 compatible.
set -uo pipefail
# shellcheck source=hooks/mapped-repo.sh
. "${BASH_SOURCE[0]%/*}/mapped-repo.sh"

need_map "$(field .cwd)"
ask stop
exit 0
