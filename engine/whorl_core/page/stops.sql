-- What the page in this folder was last given, so that the next map can be sent as what differs.

CREATE TABLE IF NOT EXISTS last (key TEXT PRIMARY KEY, value TEXT) WITHOUT ROWID;

-- Everything on it by a hash of what it holds: the pictures, the files of code, and the rest as one.
CREATE TABLE IF NOT EXISTS parts (
  kind TEXT NOT NULL,              -- picture, source or rest
  id TEXT NOT NULL,
  hash TEXT NOT NULL,
  PRIMARY KEY (kind, id)
) WITHOUT ROWID
