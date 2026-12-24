### Added

- **Whorl points out code in a loop that can never run.** `engine/whorl check` lists code after a `return`, `throw`, `break` or `continue`, and the side of an `if` whose condition always says the same, such as `if (false)`. A constant with a name, such as `DEBUG`, is left alone.
