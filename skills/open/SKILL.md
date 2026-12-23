---
name: open
description: Open the Whorl viewer at a node, finding, or layer.
disable-model-invocation: true
argument-hint: "[node or finding]"
---

# /whorl:open

Open the map in the user's browser. The request: `$ARGUMENTS`

1. From the repo's root, run the command below. If the request names a box, a picture, a layer or a finding, pass it as
   one quoted argument after `open`, by id (`wh-7f3a`, `fn-chargeCard`, `f-checkout#charge`) or by name (`"Cart
   service"`). Pass `--sample` if they ask for the sample. With no request, pass nothing.

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/engine/whorl" open
   ```

2. Tell the user in one or two lines what it printed: what's open and where the page is. If it says there is no map
   yet, say that they are looking at the sample app and that nothing in it is their code. If it couldn't open a
   browser, give them the path to open.

3. If the name matched more than one thing, show the ids it listed and ask which. If it matched nothing, say so. Don't
   guess another name.

Don't read `.whorl/graph.json` or the page into the conversation: both are large, and the viewer shows them.
