# names: friendly names by Claude

| File | What it does |
| --- | --- |
| [`things.py`](things.py) | Lists what can have a friendly name, with the facts that a name is made from |
| [`keys.py`](keys.py) | Tells whether a name was given to the same code as today's |

An app, a flow, a function and a loop can have one. Databases, queues and outside services are called by their own names already.

**A script chooses and describes, Claude only words.** `unnamed` hands out what has no name yet with its facts, and `post_label` keeps
the names. Both are tools of [`serve`](../serve/README.md). The skill `label-clusters` has a small model use them.

**A name belongs to the code it was made from.** `labels` keeps a key of that code with each name. When the code is another one now, the
name leaves the map's boxes. The box's details still show it, and say that it is about older code, and `unnamed` hands the thing
out again. For a flow only its steps count, and for an app what it is built on and what it uses, so most commits leave them alone.
