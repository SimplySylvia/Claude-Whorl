#!/usr/bin/env bats
# What the pr-diagram skill is told for each branch of its evals, without a model.

setup() {
  root=$(cd "$BATS_TEST_DIRNAME/../.." && pwd)
  cd "$BATS_TEST_TMPDIR" || exit 1
}

# listed <branch>: what `whorl draw` says of it.
listed() {
  bash "$root/evals/_fixture/branch.sh" "$1"
  run "$root/engine/whorl" draw --compare main
  [ "$status" -eq 0 ]
}

@test "a retry that gets a limit is worth a picture of its loop" {
  listed retry
  [[ ${lines[0]} == "Worth a picture"* && ${lines[1]} == *"src/pay.ts:5"*"(lp-"* ]]
}

@test "a request that also goes to a mail service is worth a picture of its path" {
  listed path
  [[ ${lines[0]} == "Worth a picture"* && ${lines[1]} == *"POST /orders"*"the path has other steps" ]]
}

@test "a function with another name is worth none" {
  listed rename
  [[ $output == "Nothing looks different"* ]]
}
