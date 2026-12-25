### Added

- **The map starts with the whole system.** The first picture shows each app in the repo and the databases, queues and outside services its code calls. An app opens its web routes, queue workers, timed jobs and folder. "All folders and files" leads to everything else. A library, which has no app to start, still opens on its folders.
- **The Stack tab works on real repos:** what each app is built with, its versions, and where it runs when a Dockerfile or the like says so.
- **More logos:** 34 frameworks, databases and services.

### Changed

- **A repo named `@acme/root` is called `acme` on the map,** and one named `root` goes by its folder.
