# model: questions about the map

Works out answers from the tables in `data/`: which findings are open, how healthy a box is, what a box opens. It draws nothing
and never touches the page.

| File | What it holds |
| --- | --- |
| [`graph.js`](graph.js) | Questions about the pictures themselves: what is in them, what opens what, and where they loop. |
| [`openers.js`](openers.js) | Which boxes open each picture, worked out once for every map. |
| [`findings.js`](findings.js) | Questions about findings: how severe, whether open, and which boxes they touch. |
| [`changes.js`](changes.js) | What a commit changed: which functions, which boxes and wires on each picture, and which findings. |
| [`timeline.js`](timeline.js) | The commits on the timeline: which there are, how each is written, and which picture of an older one is the same. |
| [`health.js`](health.js) | The health score behind the heat map. |
| [`machines.js`](machines.js) | How healthy a state machine is. |
| [`modules.js`](modules.js) | Modules: the folders the code lives in. On the System picture they are the repos, and on a folder's picture the circles of imports. |
| [`names.js`](names.js) | The names that Claude gave: which one a box has, and whether to show it. |
| [`tech.js`](tech.js) | What each part is built with, and which logo stands for it. |
| [`walk-code.js`](walk-code.js) | A play-through made from the code alone: the way of a request through its flow. |
| [`mermaid.js`](mermaid.js) | The current picture as Mermaid text. |
