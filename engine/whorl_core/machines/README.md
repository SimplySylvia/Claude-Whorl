# machines: the values that act as a state

| File | What it does |
| --- | --- |
| [`look.py`](look.py) | Notes, while a file is read, its state variables, its flags, and the statuses it writes in new objects |
| [`carriers.py`](carriers.py) | Puts together what all files do with one value |
| [`score.py`](score.py) | Scores each value, and keeps the ones that act as a state |
| [`picture.py`](picture.py) | Draws them as the list that the page shows under States |

**A state machine** here is a field of a type such as `Order.status`, a React state, a variable that several functions share, or true/false
flags that are set or read together. The page lists them under States.

**The score** counts signs in the code: a type with a fixed set of names (3), two names or more that the code sets (2), two places or more
that compare it (2), two functions or more that set it (1), and a name such as `status` or `step` (1). Setting it to something other than a
fixed name takes off 4, unless its type has a fixed set. At 5 it is a state machine. At 3 or 4 it is a possible one.

**What is left out** scores high enough and still isn't a state: a value that nothing changes, such as the `variant` of a button, and a
variable that lives inside one function. A status that nothing sets in the code Whorl can follow stays a possible one, since a database
may set it.

What the types say comes from the clues of rule WH034, which looks at the same things. It is read whether that rule is on or off.
