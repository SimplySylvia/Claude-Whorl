# source: the repo's code on disk

| File | What it does |
| --- | --- |
| [`files.py`](files.py) | Asks git which files there are, and what each holds now |
| [`commits.py`](commits.py) | Asks git which commit the repo is at, what it says, which files it changed and which branch is the main one |
| [`cache.py`](cache.py) | Keeps the facts of each file by what it holds |
| [`scan.py`](scan.py) | Gets the facts of files, from the cache or the code, and reads each content only once |

Git already has a hash of every committed file, so only the files a person has changed are hashed again. The facts are kept
under that hash in the plugin's data folder, never in the repo. Going back to an old commit, or to another branch, finds the facts
that are already there. An update of Whorl reads everything anew in a folder of its own. The folders of others go away once nothing was added to
them for 14 days.

Read: `.ts`, `.tsx`, `.mts` and `.cts` files that git tracks or would track. Left out: what `.gitignore` names, `.d.ts` files, links and
submodules.
