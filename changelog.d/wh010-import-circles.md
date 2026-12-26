### Added

- **WH010 finds files that import each other in a circle.** It is Medium when one of them uses an import while it loads, because then the order of loading decides whether it is there, and Low when all of them only use the others inside functions. Imports of types alone don't count.
- **Each circle has a picture.** Open **Import circles** on the picture of all folders and files to see them.
