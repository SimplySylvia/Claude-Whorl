#!/usr/bin/env bash
# Run `claude plugin validate --strict DIR`, allowing one known warning.
#
#   assets/src/validate-strict.sh [DIR]    DIR defaults to .
#
# Claude Code warns that a CLAUDE.md at the plugin root is not loaded as plugin context, and --strict fails on that
# warning. Whorl's CLAUDE.md is for Claude Code working in this repo, not context shipped with the plugin, so that
# warning is allowed when it is the only one: --strict output whose one finding is that warning, with no error,
# passes. Its bullet is "❯", or ">" when the terminal has no Unicode. Any other warning or error still fails, as does a failed run of `claude` itself. Bash 3.2 compatible.
# Adapted from Claude-Quorum's assets/src/validate-strict.sh, which allows its bin/ warning the same way.
set -u

dir=${1:-.}
out=$(claude plugin validate --strict "$dir" 2>&1)
s=$?
printf '%s\n' "$out"
[ "$s" -eq 0 ] && exit 0

# It validates the marketplace and the plugin, each with its own "Found N warning(s)" line. Plugin directory checks
# print "Found N plugin directory warning(s)", which do not change the result, so they are not counted.
warns=$(printf '%s\n' "$out" | grep -oE 'Found [0-9]+ warnings?' | awk '{ n += $2 } END { print n + 0 }')
if [ "$warns" -eq 1 ] &&
  printf '%s\n' "$out" | grep -qE "(❯|>) root: CLAUDE.md at the plugin root is not loaded as project context" &&
  ! printf '%s\n' "$out" | grep -qiE 'found [0-9]+ errors?'; then
  echo "validate-strict: the only warning is the root CLAUDE.md one, which Whorl allows (see assets/src/validate-strict.sh)"
  exit 0
fi
exit "$s"
