#!/usr/bin/env bash
# Run Whorl's evals: the skills and the agent on a small app, with graders.
#   evals/run.sh [eval options]   for example `evals/run.sh --case audit-asked-for-a-fix`
# Every run makes real model calls on your Claude account. It stops with partial results once it has spent
# WHORL_EVAL_MAX_COST US dollars (default 10), which is checked before each case starts. CI runs no evals.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

max_cost=${WHORL_EVAL_MAX_COST:-10}
if ! [[ $max_cost =~ ^[0-9]+([.][0-9]+)?$ ]]; then
  echo "run.sh: WHORL_EVAL_MAX_COST must be a number of dollars, got: $max_cost" >&2
  exit 2
fi

cd "$root"
# Whorl's own MCP server has to run, since it is what is tried. Bash isn't granted: evals only allow it inside a sandbox,
# which Windows doesn't have. So /whorl:audit can't bring the page up to date here, and nothing grades that.
tools=()
for tool in findings excerpt whorl_context callers impact path query draw unnamed post_triage post_label; do
  tools+=("mcp__plugin_whorl_whorl__$tool")
done
exec claude plugin eval . --scaffold --trust-plugin --ablation none --mocks off --max-cost-usd "$max_cost" --no-publish \
  --allow-tools Write Edit "${tools[@]}" -j 2 "$@"
