### Added

- **Whorl points out loops whose condition never changes.** `engine/whorl check` lists a loop when its condition reads only variables, nothing that can run during the loop gives them a new value, and there is no other way out. It stays quiet when it can't be sure, such as when a date or another object is changed from inside.

### Fixed

- **`engine/whorl check` works in a repo with no code to map.** It used to stop with an error.
