# page: what a person looks at

| File | What it does |
| --- | --- |
| [`write.py`](write.py) | Writes the viewer and the map's data into `.whorl/view/`, and what changed since the last time |
| [`parts.py`](parts.py) | Takes a map apart into pictures and files, and finds the ones that differ |
| [`stops.py`](stops.py) | Remembers what the page was last given, and lets one process at a time write it |
| [`stops.sql`](stops.sql) | The tables that is kept in, `.whorl/view/stops.db` |
| [`browser.py`](browser.py) | Opens a file in the browser, on Linux, macOS, Windows and WSL |

## How an open page keeps up

There is no server, and a page opened from disk may only read scripts that sit beside it. So there are three kinds:

| Script | What it holds | Read |
| --- | --- | --- |
| `data.js` | The whole map | once, when the page opens |
| `newest.js` | The number of the newest stop, and the commit it is of | four times a second |
| `changes/<number>.js` | What that stop changed: the pictures and files that differ, and all findings | when `newest.js` names a stop the page hasn't seen |

A stop is one map the page was given. The numbers start again, under another `run`, when the page itself is another one: a new
version of the viewer, or another app. Then an open page loads itself again. So does one that slept through more than 50 stops.

The page itself is built from [`viewer/`](../../../viewer/).
