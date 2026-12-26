# history: the maps of past commits

| File | What it does |
| --- | --- |
| [`fill.py`](fill.py) | Walks back from the newest commit, maps each one, and keeps what it changed |
| [`background.py`](background.py) | Does that by itself, in a process that gives way to all others |
| [`commits.py`](commits.py) | Asks git which commits there are, and which of them changed something Whorl reads |
| [`copy.py`](copy.py) | Checks old commits out in a copy that nobody sees, so that the repo itself is left alone, and copies the store for it. `draw/` uses it too |
| [`changes.py`](changes.py) | Says how to turn one map into another, in as few words as it can |
| [`moves.py`](moves.py) | Finds the functions and files that have another name in the older map |
| [`kept.py`](kept.py) | Reads and writes what is kept, in `.whorl/history/` |

## What is kept

| Script | What it holds |
| --- | --- |
| `stops.js` | Every commit, the newest first: its title, its size, and how many findings came and went with it |
| `whole.js` | The whole map of the newest commit, packed in the same way. A page starts from it when its own map also has edits that aren't committed |
| `<commit>.js` | How to turn the map of the next newer commit into the map of this one, packed with zlib |

A page opened from disk may only read scripts that sit near it, so these are scripts too. Going back one commit reads one of them. A
commit that changed no code has no script, since its map is the same.

**The newest commit goes first.** Each older one is brought up to date from the one after it, so only the files that differ are read.
After a new commit, the walk stops where it meets what is kept already. An amended or rebased commit isn't on the way any more, and
what was kept of it is deleted.

**Old commits are checked with today's rules and today's settings,** so that two of them can be compared. When the rules, their settings
or Whorl itself change, everything is made again. What people dismissed isn't in here: the page knows that from today's findings.

**It fills in by itself.** `whorl open` and every commit on an open page start a process in the background, which has the lowest
priority and stops after 10 minutes. The next one goes on from there. When you commit while it works, it begins again at the new commit.
A team says how far back it goes in `.whorl/config.toml`, and 0 turns it off:

```toml
[history]
commits = 100                        # 300 when this isn't here
```

The environment variable `WHORL_HISTORY=off` turns it off on one computer.

**A box of the first picture stands where it stands today.** One that is gone today stands where it was put when the walk first met it.
