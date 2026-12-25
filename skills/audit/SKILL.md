---
name: audit
description: Have Claude read the code behind Whorl's findings, explain each in a paragraph, and flag the likely false alarms.
disable-model-invocation: true
argument-hint: "[file, rule, severity or finding]"
---

# /whorl:audit

Have the Auditor explain Whorl's findings. The request: `$ARGUMENTS`

These are settings. One that still reads as `${user_config…}` wasn't set, so use its default.

- Agent depth: ${user_config.agent_depth} (default `full`)
- Auditor model: ${user_config.auditor_model} (default `opus`)

1. If the agent depth is `scripts`, tell the user that their Whorl settings allow no agents, and stop.

2. Choose the findings with the whorl MCP tool `findings`:
   - With no request, ask for `explained: false` with `severity: high`, and then with `severity: med`.
   - With a file, a rule such as `WH005` or a severity in the request, pass that, with `explained: false`.
   - With a finding's id, take that one, explained or not.

   If it says there is no map, tell the user to run `/whorl:map` first, and stop. If nothing is left to explain, say so and
   stop. Take the first 12 at most, the worst first, since each one takes a while to read.

3. Start one `whorl:auditor` agent, with the auditor model unless that is `inherit`. Its prompt is this line with the ids, and
   nothing else. Don't add your own view of the findings.

   ```
   Explain these findings: wh-…, wh-…
   ```

4. When it is done, bring the page up to date from the repo's root:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/engine/whorl" export && "${CLAUDE_PLUGIN_ROOT}/engine/whorl" open --no-browser
   ```

5. Tell the user in a few lines: how many it explained and how many are left, then each likely false alarm with its file, line
   and reason, then the ones that depend on something the code doesn't show. The page has the whole explanation beside each
   finding: `/whorl:open <id>` opens it there.

Every finding is still open. Only the user decides to dismiss one, with "Dismiss" on the page or by telling you which one and
why. Don't dismiss any of your own accord.

Whorl shows problems and doesn't fix them. If the user asks here for a fix, give them the explanation, and say that "Copy for
Quorum" on the page hands the finding with its evidence to whoever fixes it. Don't suggest a fix or change code in this command.
