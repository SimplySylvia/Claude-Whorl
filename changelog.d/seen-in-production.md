### Added

- **A finding shows what production says about it.** After `whorl ingest`, its card has how often its code ran, the slowest trace it was in, and how the database does its query. A query by a column without an index also shows how big the table is. Production never makes a finding or changes one, so `findings.json` stays the same for the same commit.

### Fixed

- **A finding that Claude hasn't explained no longer shows an empty card.** It said "undefined".
