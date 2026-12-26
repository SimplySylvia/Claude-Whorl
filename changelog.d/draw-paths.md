### Added

- **`whorl draw` also draws a path and the whole system.** `whorl draw 'POST /orders' --compare main` shows where that request goes now, with
  what is new in teal. `whorl draw system --compare main` shows who talks to whom: the apps, databases, queues and outside services.
  When something goes away, both get a half for before too.
