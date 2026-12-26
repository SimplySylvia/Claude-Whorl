# data: the map this page shows

Reads `graph.json` and `findings.json`, whose format is in [`engine/schema`](../../../engine/schema/), and turns them into
the tables the rest of the viewer works from. Nothing here imports from another folder.

| File | What it holds |
| --- | --- |
| [`index.js`](index.js) | The map this page shows, as the tables the viewer reads. `README.md` says what each one holds. |
| [`load.js`](load.js) | Turn graph.json and findings.json into the short-keyed tables the viewer reads. |
| [`apply.js`](apply.js) | Add a change to a map: the pictures and files of code that differ, as `whorl` writes them for a page that is open. |
| [`past.js`](past.js) | Turn a map into the map of an older commit, from what `whorl history` keeps of each one. |

## The tables

The names and keys are short because the v4.28 demo's drawing code came over with them. An id written `picture#box` names a
box anywhere on the map. Inside a picture, a box's id stands alone.

| Table | Keyed by | What it holds |
| --- | --- | --- |
| `G` | picture | The pictures, below |
| `F` | a list | The findings, below |
| `RULES` | rule | `t`, its title, and `lim`, what it can't see |
| `MARKS` | finding | The lines it points at: `f` file, `l` line or `span` from and to, `k` kind (`cause`, `effect`, `missing`, `guard`), `n` step, `t` the words, `note` |
| `RTEV` | finding | What production showed about it, in the sample |
| `SEEN` | finding | The same for a repo of your own: `says`, `seen`, and `flow` and `step`, the trace to draw and its box |
| `CODE` | file | `start`, the number of its first line, and `lines` |
| `BLAST` | picture | The boxes this branch touches |
| `TECH` | service | What it is built with: `l` language, `s` stack, `rt` where it runs |
| `REPO` | service | `[name, path, manifest]` of the repo it lives in |
| `SYSLOGO`, `SYSICO` | service | Its logo, and its pictogram |
| `SMW` | `picture#box` | The state a box writes: `[machine, to, where, from]` |
| `SMLOOP` | `picture#box` | The state a loop writes: `[machine, from, to]` |
| `SMSYS` | service | The state machines it takes part in |
| `SMFN` | function's picture | `[machine, summary, 'crit']` for each it changes, the last only when nothing guards the change |
| `SMFNS` | function's picture | The same in a few words |
| `RT` | `picture#box` | Production numbers: `p95` ms, `rps` calls a second, `err` %, `budget` ms, `note` |
| `RTE` | `picture#from>to` | Calls a second along a wire |
| `LOGS` | `picture#box` | `[level, count, pattern]` for each kind of log line |
| `DBQ` | `from>to` | A query on a table of the Data view: `sql`, `calls`, `p95` or `mean` and `slowest`, `plan`, `logic`, `issue`, `sm`, and `go`, the box that sends it. Of several between two boxes, the others have `from~2>to` and so on |
| `QCHIP` | `picture#box` | `[text, severity, table]` of the query chip beside a box. `table` is the `picture:box` it leads to |
| `TABLES` | table | `cols`, `idx`, `note`, `sm`, the state machine it stores, `stored`, its name in the database, and `uses`, the places in the code: `at`, `does`, `writes`, `go` |
| `TRACE` | one | The slowest trace: `total` ms and `spans`, each `[service, name, start, length, box, failed, depth]` |
| `PLAY` | play-through | `title`, `src`, `sm` and `steps` |
| `INTEG` | a list | Where production data comes from |

A **picture** has `layer` (-1 Platform, 0 System or a folder, 1 Flow or a file, 2 Function, 3 Loop), `title`, `nodes`, `edges`, and where they apply `name` (what the page calls it, when its layer doesn't say so), `note` (what isn't drawn), `lens` (`state`,
`index` or `data`), `file`, `start`, `codeOf` (the picture whose code it shares), `comments` (its groups) and, for a state
machine, `init`, `score`, `scoreWhy` and `flags`.

A **box** has `id`, `label`, `sub`, `kind`, `x` and `y` (its column and row), `lines` (from and to in the file), `child` or `flows`
(what it opens), `res` (on Platform, what the files say about a part) with `runs` (the app on System that it runs), and flags such as `io`, `possible`, `terminal` and `dead`.

A **wire** has `f` and `t` (from and to), `k` (its kind), `l` (its label), `max` (a loop's limit) and flags such as `trace` and `ung`
(unguarded).

A **finding** has `id`, `rule`, `title`, `file`, `stack` (the boxes it touches on each layer), `path` (its steps), `why`, `conf`, `reach`,
`base` (its severity before those two count), `status`, `isNew` and `claude` (what the agent wrote).

`replaceMap` in `index.js` puts the next map in the place of this one while the page is open, and `showMap` one of any commit. Every table is a new object then, so read a
table when you need it, and don't keep a part of one from when the page loaded.

Names that begin with `_`, such as `_lay` on a picture or `_pts` on a wire, aren't data. `layout/` adds them once it has worked
them out.
