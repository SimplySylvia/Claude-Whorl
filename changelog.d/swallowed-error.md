### Added

- **Rule WH007 finds a retry loop that swallows its errors:** the `catch` leaves no trace, and nothing after the loop tells that every
  try failed.
