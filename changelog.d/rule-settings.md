### Added

- **A team can choose its rules.** `.whorl/config.toml` turns a rule off, changes how serious it is, or keeps it out of some folders. `engine/whorl rules` lists every rule and how it is set, and `--off WH004` or `--on WH004` changes one.

### Changed

- **A new rule needs only its own file and its examples.** Whorl finds the rules by their file names.
