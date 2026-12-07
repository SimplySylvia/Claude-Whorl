#!/usr/bin/env bats
# The repo-level rules from CLAUDE.md and PRD.md's repository layout.

setup() { cd "$BATS_TEST_DIRNAME/../.." || exit 1; }

@test "plugin and marketplace manifests are valid JSON named whorl" {
  [ "$(jq -r .name .claude-plugin/plugin.json)" = whorl ]
  [ "$(jq -r .name .claude-plugin/marketplace.json)" = whorl ]
  [ "$(jq -r '.plugins[0].source' .claude-plugin/marketplace.json)" = ./ ]
}

@test "hooks/hooks.json is valid JSON with a hooks object" {
  [ "$(jq -r '.hooks | type' hooks/hooks.json)" = object ]
}

@test "there is no top-level bin/ folder" {
  [ ! -e bin ]
}

@test "every skill folder has a SKILL.md whose name matches the folder" {
  n=0
  for d in skills/*/; do
    name=$(basename "$d")
    [ -f "$d/SKILL.md" ]
    grep -qx "name: $name" "$d/SKILL.md"
    n=$((n + 1))
  done
  [ "$n" -gt 0 ]
}

@test "every agent has name, description and model in its frontmatter" {
  for f in agents/*.md; do
    grep -q '^name: ' "$f"
    grep -q '^description: ' "$f"
    grep -q '^model: ' "$f"
  done
}

@test "prototype/ is locked: one commit touches it and it has no uncommitted change" {
  run git log --format=%H -- prototype/
  [ "$status" -eq 0 ]
  [ "$(printf '%s\n' "$output" | grep -c .)" -eq 1 ]
  git diff --quiet HEAD -- prototype/
}
