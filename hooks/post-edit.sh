#!/usr/bin/env bash
# PostToolUse hook for Write and Edit: tell Claude when its edit brought a new High or Medium finding, and else say nothing.
#
# It never blocks and never asks for a change. Only files that Whorl maps are looked at. Bash 3.2 compatible.
set -uo pipefail
# shellcheck source=hooks/mapped-repo.sh
. "${BASH_SOURCE[0]%/*}/mapped-repo.sh"

file=$(field .tool_input.file_path)
file=${file//\\//}  # on Windows a path has backslashes
case $file in *.ts|*.tsx|*.mts|*.cts|*.py) ;; *) exit 0 ;; esac
case $file in /*|[A-Za-z]:/*) ;; *) file="$(field .cwd)/$file" ;; esac

need_map "${file%/*}"
ask edit
exit 0
