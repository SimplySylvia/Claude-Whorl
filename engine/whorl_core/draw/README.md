# draw: a picture of a change, for a pull request

| File | What it does |
| --- | --- |
| [`ask.py`](ask.py) | Answers a question about a change: a list, a picture or its words. The command and Claude's tool both use it |
| [`maps.py`](maps.py) | Maps the newest commit, and the one where its branch parted from the other one |
| [`changed.py`](changed.py) | Pairs the boxes of a picture before and after, says what became of each, and lists the pictures that changed |
| [`places.py`](places.py) | Gives each box a column and a row that both halves share, and cuts a big change to 12 boxes |
| [`wires.py`](wires.py) | Finds the way of each wire between the boxes |
| [`worth.py`](worth.py) | Says which changes are worth a picture, and why |
| [`words.py`](words.py) | The titles, and the text for those who can't see the picture |
| [`proof.py`](proof.py) | What is known besides the code: measured in production, checked on the branch, and expected |
| [`columns.py`](columns.py) | Draws those three below the picture |
| [`text.py`](text.py) | Measures words and breaks them into lines |
| [`svg.py`](svg.py) | Writes the picture as an SVG |
| [`png.py`](png.py) | Turns the SVG into a PNG, without a browser |
| [`mermaid.py`](mermaid.py) | Writes the same boxes as Mermaid, for where a PNG can't be uploaded |

**No model draws or places anything.** Everything comes from the two maps, so the same two commits give the same file, byte for byte.
What isn't committed yet isn't in it.

**Two halves, or one.** A function or a loop has a half for before and one for after. A path, the states of something, who talks to whom and what runs where have
only the second when things came and nothing went or changed. So has anything that is new altogether.

**Few changes are worth a picture.** They are: a loop that ends in another way, a problem that Whorl finds or no longer finds, other steps
on a path, a status that changes in another way, who talks to whom, and a part of the platform that comes or goes. A renamed function is none, and a box that only leads to it is
the same.

**What would be lost comes first.** Every run says which databases, buckets and queues the change would delete or replace, as
[`platform/lost.py`](../platform/lost.py) finds them.

**A big change is cut** to what moved and one step either side. On a path, replies that refuse go first.

**A box keeps its place.** What stayed stands in the same column and row in both halves. When both halves don't fit beside each other
in 1120 pixels, the second goes below the first, since GitHub makes a wide picture small.

**Which box is which** goes by its words and by the order of the code. A box whose words changed a little is the same one, changed. In a
function's picture a box is a call, and only its name counts. In a loop's picture the code behind it counts too.

**A name is never cut off.** It goes on in the next line, at a dot or where a new word begins. Only a long piece of code ends in "…".

**Three columns never mix.** Only this script fills "Measured in production", from the numbers in `.whorl/runtime` matched to the code before
the change, and only when it is told that the repo is private. Claude or a person gives what was checked and what is expected, and the last
is always marked as an estimate. `proof.PROOF` is the form of what is told. The command reads the same from a file:

```bash
echo '{"private": true, "expected": {"says": "about 0.3 s", "why": "The query for each order is most of the time."}}' > proof.json
engine/whorl draw 'listOrders()' --compare main --png --proof proof.json
```

`fonts/` has the design system's two fonts as TrueType files, which [`resvg-py`](https://github.com/baseplate-admin/resvg-py) needs, how
wide each character is in `widths.json`, and their licenses. No font of the computer is used.
