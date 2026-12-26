# machines: the values that act as a state

| File | What it does |
| --- | --- |
| [`look.py`](look.py) | Notes, while a file is read, its state variables, its flags, and the statuses it writes in new objects |
| [`carriers.py`](carriers.py) | Puts together what all files do with one value |
| [`score.py`](score.py) | Scores each value, and keeps the ones that act as a state |
| [`steps.py`](steps.py) | Finds loops that go through steps, where a variable says what the next turn does |
| [`before.py`](before.py) | Works out what a value can be where the code sets it, from the conditions on the way there |
| [`stored.py`](stored.py) | Finds where the code sets a status in the database, with Prisma or SQL |
| [`moves.py`](moves.py) | Works out the moves from one state to the next, where it starts and where it ends |
| [`vendors.py`](vendors.py) | Finds where the code asks for a state that Stripe keeps, and draws it |
| [`stripe.py`](stripe.py) | The states of a payment and of a subscription, as Stripe's documentation tells them |
| [`diagram.py`](diagram.py) | Draws one machine: its states, and the functions that move it |
| [`picture.py`](picture.py) | Draws the list that the page shows under States, which leads to those |

**A state machine** here is a field of a type such as `Order.status`, a field in the database, a React state, a variable that several functions share, a variable that says what the next turn of a loop does, or true/false
flags that are set or read together. The page lists them under States.

**The score** counts signs in the code: a type with a fixed set of names (3), two names or more that the code sets (2), two places or more
that compare it (2; for flags that are set together, two conditions that read one of them), a place in the database (2), two functions or more that set it (1), a name such as `status` or `step` (1),
and a loop whose next turn goes by it (1). Setting
it to something other than a fixed name takes off 4, unless its type has a fixed set. At 5 it is a state machine. At 3 or 4 it is a possible one.

**What is left out** scores high enough and still isn't a state: a value that nothing changes, such as the `variant` of a button, and a
variable that lives inside one function, unless a loop there goes through steps with it. Data that is there or not, such as `data` and `error`,
and times such as `paidAt` and `shippedAt` are no machines either: no name says what the state is. A status that nothing sets in the code Whorl can follow stays a possible one, since a database
may set it.

**A move** is a place that sets the state. Where it starts is what the function knows by then: `if (order.status === "new")` around it,
`if (order.status !== "paid") return` above it, a case of a `switch`, an earlier set, or the condition of the query itself, as in
`WHERE status = 'new'`. When nothing says it, the move starts from "any state". For a status that several parts of an app share, that wire is
red. A click only happens on what is on the screen, so for a React state it isn't.

**What isn't known:** a check in a function that calls this one, what an earlier turn of a loop did, and what another app or a person does
to the database. What tests do isn't counted, nor what fills an empty database.

**What Stripe keeps** is on the list too, once the code asks for one of its states: by name, as in `subscription.status === "past_due"`, or by the
event that tells it, such as `payment_intent.succeeded`. The states and moves are a table in `stripe.py` that a person checked against
Stripe's documentation (26 December 2026), so they have no score. A name only counts in a file that imports something from Stripe or from
the app's own module for it. "Not named here" isn't a problem by itself: a `default` may take care of the state, and
`customer.subscription.updated` comes with any. A subscription in a variable with another name, such as `s`, isn't seen.

What the types say comes from the clues of rule WH034, which looks at the same things. It is read whether that rule is on or off.
