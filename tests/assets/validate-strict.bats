#!/usr/bin/env bats
# assets/src/validate-strict.sh allows the root CLAUDE.md warning alone, and nothing else.

setup() {
  script="$BATS_TEST_DIRNAME/../../assets/src/validate-strict.sh"
  fake="$BATS_TEST_TMPDIR/fakebin"
  mkdir -p "$fake"
  PATH="$fake:$PATH"
}

fake_claude() { # $1 exit code, stdin: output
  cat > "$fake/out.txt"
  printf '#!/usr/bin/env bash\ncat "%s"\nexit %s\n' "$fake/out.txt" "$1" > "$fake/claude"
  chmod +x "$fake/claude"
}

@test "passes when validate passes" {
  printf 'ok\n' | fake_claude 0
  run "$script" .
  [ "$status" -eq 0 ]
}

@test "passes when the only warning is the root CLAUDE.md one" {
  fake_claude 1 <<'OUT'
⚠ Found 1 warning:
  ❯ root: CLAUDE.md at the plugin root is not loaded as project context. To ship context, use a skill.
⚠ Found 1 plugin directory warning:
  ❯ .claude-plugin/plugin.json icon: No icon (ICON_MISSING).
✘ Validation failed (--strict treats warnings as errors)
OUT
  run "$script" .
  [ "$status" -eq 0 ]
  [[ "$output" == *"Whorl allows"* ]]
}

@test "passes on the same warning with the plain-text bullet" {
  fake_claude 1 <<'OUT'
‼ Found 1 warning:
  > root: CLAUDE.md at the plugin root is not loaded as project context. To ship context, use a skill.
× Validation failed (--strict treats warnings as errors)
OUT
  run "$script" .
  [ "$status" -eq 0 ]
  [[ "$output" == *"Whorl allows"* ]]
}

@test "fails when another warning comes with it" {
  fake_claude 1 <<'OUT'
⚠ Found 2 warnings:
  ❯ root: CLAUDE.md at the plugin root is not loaded as project context.
  ❯ skills: something else
✘ Validation failed (--strict treats warnings as errors)
OUT
  run "$script" .
  [ "$status" -eq 1 ]
}

@test "fails on an error even with only the allowed warning" {
  fake_claude 1 <<'OUT'
✘ Found 1 error:
  ❯ plugin.json: bad
⚠ Found 1 warning:
  ❯ root: CLAUDE.md at the plugin root is not loaded as project context.
OUT
  run "$script" .
  [ "$status" -eq 1 ]
}

@test "fails on a different single warning" {
  fake_claude 1 <<'OUT'
⚠ Found 1 warning:
  ❯ skills: something else
OUT
  run "$script" .
  [ "$status" -eq 1 ]
}
