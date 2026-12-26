### Added

- **`whorl ingest otel <file>` puts what your app did while it ran on the map,** from a file of OpenTelemetry traces. The Runtime view (`2`) shows how often each request, job, query and function ran, how long it took and how often it failed, and the heat map (`T`) lights up what fails. Only sums are kept, on your computer: no address, no value of a query and nothing else that a person sent. Whatever has no box is named in `.whorl/ingest.log`. `/whorl:ingest` does the same from Claude Code.

### Changed

- **The page mentions a latency budget only where one is set.** Without one, how long something takes doesn't count in its health score, and the Health tab says what does.
