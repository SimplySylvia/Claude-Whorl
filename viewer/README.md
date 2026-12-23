# The viewer

The web page that shows a map. It is one HTML file with nothing to fetch, so it opens from disk and works offline.

| Path | What it is |
| --- | --- |
| [`src/`](src/) | The source, in folders by job. Start with its README. |
| [`build.mjs`](build.mjs) | Bundles the source into one page. |
| `dist/index.html` | The built page, committed so that the plugin needs no build. Never edit it by hand. |

```bash
npm --prefix viewer ci                                          # once
npm --prefix viewer run build                                   # after a change in src/, and commit dist/ with it
npm --prefix viewer run check                                   # fails when dist/ is out of date
node viewer/build.mjs --with fixtures/shopfront /tmp/whorl.html # a page that carries the sample map
```

The built page reads its map from a `data.js` beside it, which `whorl open` writes. How the page behaves was settled in the
locked demo, `prototype/whorl-demo-v4.html`. How it looks comes from [`src/design/`](src/design/). Its tests are in
[`tests/viewer/`](../tests/viewer/).
