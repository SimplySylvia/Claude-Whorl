#!/usr/bin/env bash
# Seed an eval workspace (the current directory) with a small shop that Whorl has mapped. It has two findings of the same rule:
# src/orders.ts asks the database once for each order of a shop, and src/regions.ts for each of at most three regions.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

cp -R "$here/shop/." .
git init -q -b main
git config user.name fixture && git config user.email fixture@example.com
git add -A && git -c commit.gpgsign=false commit -qm "A small shop"
"$here/../../engine/whorl" map >/dev/null
