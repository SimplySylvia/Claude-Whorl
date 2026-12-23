### Added

- **`whorl validate` checks a map before anything draws it.** It holds `graph.json` and `findings.json` to their schemas, follows every id, and refuses a finding with no path or no cause in the code. It needs Python 3.11 and nothing else.
