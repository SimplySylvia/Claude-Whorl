### Added

- **`/whorl:pr-diagram` gives a pull request the picture that explains it.** Claude starts it by itself while it writes a description. A script
  decides whether the change is worth a picture, and a rename gets none. The picture goes right after the summary with its alt text, is
  drawn again when the branch changes, and is never committed. A database, bucket or queue that the change would delete is named at the
  top. It needs GitHub CLI 2.99 to upload the PNG. Without it, the description gets the same picture as Mermaid.
