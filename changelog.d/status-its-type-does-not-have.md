### Added

- **WH034 finds a status that its type doesn't have.** It points out a comparison that is never true or a status that nothing knows, such as `'canceled'` where the type says `'cancelled'`. Where the type is only `string`, it points out a status that is spelled in two ways.
