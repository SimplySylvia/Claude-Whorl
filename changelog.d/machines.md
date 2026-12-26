### Added

- **Each state machine has its own picture.** Under States, a status opens as its states with a wire for each way from one to the next, named
  after the functions that do it. Whorl reads where a change starts from the conditions before it and from the query itself. When nothing
  checks, the wire comes from "any state", in red for a status that several parts of an app share.
- **Statuses in the database count as state machines,** whether Prisma or SQL sets them. So do fields whose type is an `enum`.
