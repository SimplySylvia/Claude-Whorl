### Added

- **Whorl points out loops that nothing can leave.** `engine/whorl check` brings the map up to date and lists each one, with the way every turn leads to the next and the reasons it might be wrong. Generators are left alone, because the code that reads from one decides when it stops.

### Fixed

- **Mapping no longer fails on `new this()`.** A class that made itself that way stopped the whole map.
