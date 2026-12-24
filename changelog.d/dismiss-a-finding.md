### Added

- **You can correct a finding.** `engine/whorl dismiss <id> --reason false-positive` keeps it away for the whole team, in `.whorl/dismissed.json`, until the code of its loop changes. `engine/whorl restore <id>` takes it back, and `engine/whorl rules` counts the false positives of each rule.
- **A comment can do the same for one place:** `// whorl-ignore WH001: reason="ends with the worker"`. Without a reason it does nothing, and the check says so.
