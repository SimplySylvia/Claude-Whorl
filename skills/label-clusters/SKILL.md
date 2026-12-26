---
name: label-clusters
description: Have a small Claude model give the map's apps, flows and most used functions friendly names, with a sentence on what each does.
disable-model-invocation: true
argument-hint: "[how many functions]"
---

# /whorl:label-clusters

Have Claude name the parts of the map in everyday words. The request: `$ARGUMENTS`

These are settings. One that still reads as `${user_config…}` wasn't set, so use its default.

- Agent depth: ${user_config.agent_depth} (default `full`)
- Label model: ${user_config.label_model} (default `haiku`)

1. If the agent depth is `scripts`, tell the user that their Whorl settings allow no agents, and stop.

2. Ask the whorl MCP tool `unnamed` for each `kind`, `app`, `flow` and `function`, with `limit: 1`, to see how many have no name
   yet. If it says there is no map, tell the user to run `/whorl:map` first, and stop. If every app and flow has a name, and the
   request doesn't ask for more functions, say so and stop.

3. Start one `whorl:namer` agent, with the label model unless that is `inherit`. Its prompt is this line and nothing else. Take at
   most 200 flows at a time, and 50 functions unless the request gives another number.

   ```
   Name all apps, up to 200 flows and up to 50 functions.
   ```

4. When it is done, bring the page up to date from the repo's root:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/engine/whorl" export && "${CLAUDE_PLUGIN_ROOT}/engine/whorl" open --no-browser
   ```

5. Tell the user in a line or two how many have a name now and how many are left, and that running this again names more. On the
   map, Claude's names have a dashed frame, and "Hide Claude text" above the findings hides them. The names from the code stay.

A name can be wrong. When the user corrects one, keep theirs with `post_label`, for the same id. A name goes from the map's boxes
once the code behind it changes, and this command gives it a new one.

Whorl shows what is there and doesn't change it. Don't edit code in this command.
