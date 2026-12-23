### Added

- **Whorl reads real code.** `engine/whorl scan` reads a repo's TypeScript and counts its files, functions, calls and loops. After the first time it reads only what changed.
- **See what was read in one file.** `engine/whorl facts <file>` prints it as JSON.
- **The TypeScript reader installs itself.** Two pinned packages, checked by hash, go in the plugin's own folder the first time code is read.
