---
name: ingest
description: Put what the app did while it ran on Whorl's map, from a file of OpenTelemetry traces or from its PostgreSQL server. How often, how fast and how often it failed, for the Runtime and Data views and the heat map.
disable-model-invocation: true
argument-hint: "[file of traces, or postgres]"
---

# /whorl:ingest

Put what the user's app did while it ran on their map.

It reads a file of OpenTelemetry traces, or asks a PostgreSQL server. If the user asks for Datadog, say that Whorl can't read
that yet, and stop. If they name neither, ask which one they have.

## A file of traces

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

## A PostgreSQL server

1. From the repo, run:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/engine/whorl" ingest postgres
   ```

   It takes the server's address from the environment variable `WHORL_DATABASE_URL`. When the user names another variable, add
   `--address-in <NAME>`. Never ask for the address or the password, never write one in a command, and don't look for one in
   files such as `.env`: the user sets the variable before they start Claude Code. Use only the server the user means.

2. If it fails, tell the user what it said and stop. If it says that no address is set, say which variable to set and that
   `engine/whorl_core/postgres/README.md` in the plugin's folder has the few lines that make a role for it.

3. If it ended with `whorl open`, run that as in step 3 above.

4. Tell the user in a few lines what was printed. Then say that `3` on the page shows the Data view, that nothing was changed in
   the database, and that no value is kept.

## Either way

Numbers aren't findings. Say what they are, and don't judge them, guess at a cause, suggest a fix or change any code: Whorl
shows what is there and doesn't fix it.
