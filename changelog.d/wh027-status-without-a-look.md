### Added

- **WH027 finds a status that a request changes without a look at the one before.** Cancelling an order that has already shipped is an example. Whorl follows web routes and tRPC mutations to the change, in Prisma or SQL. It stays quiet when the change asks for the status, or when something on the way looks at it. It is Medium.
