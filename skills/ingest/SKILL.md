---
name: ingest
description: Put what the app did while it ran on Whorl's map, from a file of OpenTelemetry traces. How often, how fast and how often it failed, for the Runtime view and the heat map.
disable-model-invocation: true
argument-hint: "[file of traces]"
---

# /whorl:ingest

Put what the user's app did while it ran on their map.

Only a file of OpenTelemetry traces can be read so far. If the user asks for Datadog or Postgres, say that Whorl can't read
those yet, and stop.

1. Find the file: the one the user named, or else ask for it. It is the JSON that the OpenTelemetry Collector's file exporter
   writes, also as `.gz`. Don't open it: it can hold what people sent to the app, and the next step reads it without showing that.

2. From the repo, run:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/engine/whorl" ingest otel "<file>"
   ```

   It counts the 24 hours up to the newest trace. `--hours <n>` reads more or fewer. If it fails, tell the user what it said and stop.

3. If it ended with `whorl open`, there is no page yet. Run:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/engine/whorl" open
   ```

4. Tell the user in a few lines what was printed: how much was read, what took the most time, and how much of it is on the map.
   Then say that `2` on the page shows the Runtime view and `T` the heat map, and that only sums are kept, on their computer.
   If it printed no budgets, add once that a team can say how long each request may take, under `[budgets]` in `.whorl/config.toml`
   (`engine/whorl_core/runtime/README.md` in the plugin's folder has an example), and that slow boxes glow then. Don't write it yourself.

Numbers aren't findings. Say what they are, and don't judge them, guess at a cause, suggest a fix or change any code: Whorl
shows what is there and doesn't fix it.
