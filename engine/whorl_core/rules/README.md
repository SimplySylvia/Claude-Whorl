# rules: problems on the map

| File | What it does |
| --- | --- |
| [`run.py`](run.py) | Runs every rule that is on and writes down what they find, in the form `findings.json` has |
| [`registry.py`](registry.py) | Finds the rules by their files |
| [`settings.py`](settings.py) | Reads what a team wants from each rule, from `.whorl/config.toml` |
| [`dismissed.py`](dismissed.py) | Keeps what people say about findings that are wrong or meant |
| [`switch.py`](switch.py) | Turns a rule on or off in that file |
| [`rule.py`](rule.py) | What a rule is, and what it says when it fires |
| [`deployed.py`](deployed.py) | What the rules about the platform have in common: which app runs where, and where it calls a package |
| [`python/`](python/) | What the rules look for in a Python file |
| [`waits.py`](waits.py) | Notes the time limits in the code, for the rule about platforms that give up earlier |
| [`env.py`](env.py) | Notes the settings that the code reads, for the rule about those that nothing sets |
| [`clues.py`](clues.py) | Gets back what a rule saw while the code was read |
| [`severity.py`](severity.py) | How serious a finding is |
| [`boxes.py`](boxes.py) | Finds the picture and the box that a line is drawn in |
| [`objects.py`](objects.py) | Reads an object that is written out in the code |
| [`turns.py`](turns.py) | What the rules about loops that never end have in common |
| [`lists.py`](lists.py) | What the rules about loops over a list have in common |
| [`effects.py`](effects.py) | What the rules about React effects have in common |
| [`flags.py`](flags.py) | What the rules about true/false flags have in common |
| [`limits.py`](limits.py) | What decides whether a loop goes on, and whether something ends it |
| [`promises.py`](promises.py) | Which lists are short, and which connections take one thing at a time |
| [`layers.py`](layers.py) | How the tries of loops, helpers and queues multiply along the calls |
| [`retries.py`](retries.py) | What the rules about trying again have in common |
| [`tries.py`](tries.py) | Notes what tries again and how often, for the rule about stacked retries |
| [`slow.py`](slow.py) | Tells which calls reach outside the program, by their names |
| [`starts.py`](starts.py) | Finds what starts a function: a request, a job or a timer |
| [`surely.py`](surely.py) | Notes the calls that a function makes each time it runs, for the rule about queues |
| [`states.py`](states.py) | What the rules about statuses have in common: the names a type gives, and where the code uses them |
| [`wh001.py`](wh001.py) | A loop that nothing can leave |
| [`wh002.py`](wh002.py) | A loop whose condition nothing can change |
| [`wh003.py`](wh003.py) | A loop that changes the list it goes over |
| [`wh004.py`](wh004.py) | Code in a loop that can never run |
| [`wh005.py`](wh005.py) | A slow call that every turn makes in the same way |
| [`wh006.py`](wh006.py) | A loop that goes through its own list again for each item |
| [`wh007.py`](wh007.py) | A loop that tries again after a failure and never says that anything failed |
| [`wh008.py`](wh008.py) | Functions that call themselves again on every way through |
| [`wh009.py`](wh009.py) | A function that nothing uses |
| [`wh010.py`](wh010.py) | Files that import each other in a circle |
| [`wh011.py`](wh011.py) | A file that many files need, and that needs many itself |
| [`wh012a.py`](wh012a.py) | A loop that tries again for ever |
| [`wh012b.py`](wh012b.py) | A loop that tries the same thing again without waiting |
| [`wh014.py`](wh014.py) | Apps that ask each other in a circle |
| [`wh015.py`](wh015.py) | One query or request for each item of a list |
| [`wh016.py`](wh016.py) | A retry with no time limit on its request, or with the same waits for everybody |
| [`wh017.py`](wh017.py) | A React effect that starts a timer or a listener and never takes it away |
| [`wh018.py`](wh018.py) | A React effect that sets what makes it run again |
| [`wh019.py`](wh019.py) | Work from a queue that always hands the same work on again |
| [`wh020.py`](wh020.py) | Retries inside of other retries, which together make too many tries |
| [`wh021.py`](wh021.py) | A loop over pages that trusts the answer to end it |
| [`wh022a.py`](wh022a.py) | Work in a loop that nothing waits for |
| [`wh022b.py`](wh022b.py) | Questions asked one after the other though none needs the one before; off by default |
| [`wh022c.py`](wh022c.py) | One request for each item of a list, all at the same moment |
| [`wh023.py`](wh023.py) | A timer that asks again before the last answer is back, or a loop that waits for ever |
| [`wh024.py`](wh024.py) | An answer that every request works out again when it leaves the cache. Off by default |
| [`wh025.py`](wh025.py) | A query by columns that no index starts with |
| [`wh027.py`](wh027.py) | A request that sets the status of a row, whatever the status is now |
| [`wh030.py`](wh030.py) | True/false flags that together say one thing |
| [`wh031.py`](wh031.py) | A place that turns on one flag of a pair and forgets the other |
| [`wh034.py`](wh034.py) | A status that its type doesn't have, or that is spelled in two ways |
| [`wh035.py`](wh035.py) | A status in the database that the code asks for and nothing sets |
| [`wh036.py`](wh036.py) | A branch that gives a value for most of a type's statuses, and none for the rest |
| [`wh037.py`](wh037.py) | A status whose type is only a text |
| [`wh039.py`](wh039.py) | A status that is set without the time that goes with it |
| [`wh040.py`](wh040.py) | A job that overwrites the status that a request has set in the meantime |
| [`wh042.py`](wh042.py) | A job queue in a Redis that removes keys when it is full |
| [`wh043.py`](wh043.py) | A worker or a timer on a part that has no CPU between requests |
| [`wh044.py`](wh044.py) | A time limit in the code that is longer than the platform's |
| [`wh045.py`](wh045.py) | A setting that the code reads and nothing sets |

**A rule says what it saw, never what to write instead.** Every finding has a path of boxes to follow and at least one line marked as
the cause. It also carries the reasons it might be wrong.

**Severity** starts at the rule's own level. It is one lower in a test, and one lower when the rule isn't sure.

**A finding keeps its id** (`wh-` and 12 digits) while its loop or function stays the same, also when the code moves. The id is made
of the rule, the loop or function, and its code. A rule about a small part of a function can say so, and then only that part counts.

**To add a rule,** write `wh###.py` here with a `RULE`, and put `fire.ts` and `nofire.ts` in
[`../../rules/fixtures/WH###/`](../../rules/). The checker finds it by its name. Then describe it for the people who use Whorl, in
[What Whorl looks for](../../../docs/what-whorl-looks-for.md), with an example. A test fails until the page has it.

**A rule can look at the code itself** when the map doesn't hold what it needs. It gives its `RULE` a `look`, which gets every file once,
taken apart into functions, loops, calls and variables, and yields a `Clue` for what it sees. `clues(db, "WH###")` gives them back when
the rule runs on the whole map. `wh002.py` is a short example. Clues are kept like all other facts, so only files that changed are looked
at again, and a change to a rule makes every file be looked at again by itself. A `look` is for TypeScript. One for Python goes in
[`python/`](python/), and the rule names it as its `look_python` and gets `fire.py` and `nofire.py` too.

**A team sets the rules** in `.whorl/config.toml`, which it commits:

```toml
skip = ["src/generated/"]            # every rule leaves these alone

[rules]
WH004 = "off"                        # off, on, or how bad it is: info, low, med, high
WH003 = { severity = "high", skip = ["**/*.test.ts"] }
```

`engine/whorl rules` lists every rule and how it is set. A level set here takes the place of the rule's own, and is still one lower in a
test and when the rule isn't sure. A name that doesn't exist stops the check with a message, so a typing mistake can't turn a rule off
or leave it on unnoticed.

**A person corrects a finding** with `engine/whorl dismiss wh-290b6d918640 --reason false-positive --note "…"`. The reason is
`false-positive`, `intended`, `test-only`, `wont-fix`, or `other` with a note. It is kept in `.whorl/dismissed.json`, which the team
commits, with the name git has for the person. The finding stays away when the code around it moves. It comes back when that code
changes, and then says what was said before. `engine/whorl rules` counts the false positives of each rule.

A comment does the same for one place. It goes on the line of the cause or the loop's first line, or right above one of them:

```ts
// whorl-ignore WH001: reason="ends with the worker"
while (true) await next()
```

Without a reason it does nothing, and `engine/whorl check` says so.
