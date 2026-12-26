#!/usr/bin/env bash
# The small shop, on a branch with one change.
set -euo pipefail
bash "$(dirname "$0")/../_fixture/branch.sh" rename
