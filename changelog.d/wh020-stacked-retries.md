### Added

- **WH020 finds retries on top of retries.** A job that is tried 5 times, with a request in it that is tried 4 times, makes 20 tries. Whorl follows the calls from one to the other and reports more than 10. It is High. It knows retry loops, helpers, five retry packages and the `attempts` of Bull and BullMQ.

### Fixed

- **A retry loop around `backOff(() => …)` counts as a retry loop.** The rules about retries took that call for a wait.
