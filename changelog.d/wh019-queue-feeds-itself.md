### Added

- **WH019 finds a queue or an event that feeds itself.** A worker hands the same job on again each time, or each time it fails, with no count, pause or condition that could end it. It follows the way through other functions, queues and workers.

### Fixed

- **A Trigger.dev task that starts itself leads back to its own flow.** Whorl didn't recognise a task that is started in the file that makes it.
