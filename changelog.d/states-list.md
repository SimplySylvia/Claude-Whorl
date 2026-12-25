### Added

- **States lists the statuses in your code.** Whorl looks for values that act as a state: a field such as `Order.status`, a React state with a few fixed names, or true/false flags that belong together. Each is scored, and the page shows what the score is made of, the names, and every place that sets or compares it, with a link to the code. One that Whorl is less sure of is drawn faint.
