---
name: map
description: Index the repo, run Whorl's rules, print the first findings, and open the map in the browser.
disable-model-invocation: true
---

# /whorl:map

Map the user's repo and show it to them.

1. From the repo, run the command below. The first run downloads the packages that read your code, once.

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/engine/whorl" export
   ```

   If it fails, tell the user what it said and stop. If there is no TypeScript or Python code, say that Whorl reads only `.ts`,
   `.tsx` and `.py` files so far, and offer the sample app: `/whorl:open --sample`.

2. Open the page:

   ```bash
   "${CLAUDE_PLUGIN_ROOT}/engine/whorl" open
   ```

3. Tell the user in a few lines what the two commands printed: how much is on the map, the findings it named with their
   file and line, how many more there are, and where the page is. If it couldn't open a browser, give them the path to open.
   Then say that `/whorl:open <id>` opens the map at one of those findings, and that the page can stay open: it shows each
   commit made here by itself. For commits made elsewhere, `engine/whorl watch` in the plugin's folder does the same.
   `/whorl:label-clusters` has a small Claude model give the parts friendly names. Mention it once, and don't start it yourself.

If the first command named `.whorl/layout.json`, pass on that committing it keeps the boxes where they are for the whole team.
Don't commit it yourself.

A finding is what a rule saw, and it can be wrong. Pass it on as it was printed. Don't judge it, explain more than was
printed, suggest a fix or change any code: Whorl shows problems and doesn't fix them.

Don't read `.whorl/graph.json`, `.whorl/findings.json` or the page into the conversation: they can be very large, and the
page shows them.
