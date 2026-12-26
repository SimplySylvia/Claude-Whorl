# flows: what happens from a request to its reply

| File | What it does |
| --- | --- |
| [`make.py`](make.py) | Draws every flow of a repo: one for each entry that [`entries/`](../entries/) finds |
| [`replies.py`](replies.py) | Notes, while a file is read, where a function answers, redirects or gives up, and on what condition |
| [`python.py`](python.py) | The same for Python: FastAPI, Flask, Django and Django REST framework |
| [`effects.py`](effects.py) | Says which calls reach out of the app: a database, a network, a queue, an event |
| [`steps.py`](steps.py) | Chooses the steps of a flow that matter |
| [`draw.py`](draw.py) | Draws one flow |
| [`lists.py`](lists.py) | Draws the lists that lead to the flows: web routes by their path, queue workers and timed jobs |

**A step** is a call that reaches out of the app or is waited for, a call to a function of the repo that does so somewhere below it, or
a loop with such a step in it. A handler that has none gets the call whose result it returns. Other calls aren't drawn: the box
of the handler opens its function, which has them all.

**A handler with one or two steps** says little, as many only pass the work on. So the functions it calls are written out in its place,
in a frame with their name. A flow has at most eight steps. When there are more, events, loops and calls out of the app stay, and the picture's
`note` says how many aren't drawn.

**Work for a queue** leads on: below the step that hands it out is a box for the worker that picks it up, with a dotted wire that has the
queue's name as its `topic`. The box opens the worker's own flow. With more than two workers, one box stands for all. A flow that hands
work to itself has a wire back to its start. A call that asks for an address of a route in the repo leads to that route's flow in the
same way, with a solid wire. On the pictures of functions, those calls open the flow too, so there is a way from a web page to the code
that answers it.

**The ends** hang below the step they come after, each with its condition. The last one is beside the last step. A web route always has one,
also when the code only returns a value.

**A flow is read from left to right,** five boxes to a row, or six when only one is left, so that the words are large enough to read.

**How a reply is known:** by the usual names, such as `res`, `reply`, `c` and `Response`, and by `throw`. There are no types to go by. A
handler that ends in `return notFound()` answers if that function does.

**Python code** often waits without an `await`. A call that is known for it counts as waited for: `requests`, `stripe`, a session or a cursor of a
database, and everything on `Order.objects`. The list is in [`../facts/python/syntax.py`](../facts/python/syntax.py).

**What is left out:** what runs only when something fails, except the reply; an answer sent by a function that a variable holds, such as
`if (error) return error()`; an error that is thrown again with `throw error`; which of two branches a step is in. A way in that chooses from many functions,
such as tRPC, shows the first six and how many there are.
