-- What Claude says about the map. Scripts check it and never write it. It stays when the rest of the store is made again.

CREATE TABLE IF NOT EXISTS triage (
  finding TEXT PRIMARY KEY,        -- a finding's id, which changes when its code does
  agent TEXT NOT NULL,             -- who says so
  graph_rev TEXT NOT NULL,         -- the map it was said about
  explanation TEXT NOT NULL,
  fp_reason TEXT,                  -- why the finding is likely wrong. NULL when it isn't
  cites TEXT NOT NULL              -- JSON: the boxes that show it
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS labels (
  node TEXT PRIMARY KEY,           -- a box's id
  agent TEXT NOT NULL,
  graph_rev TEXT NOT NULL,
  label TEXT NOT NULL,             -- a short name for it
  summary TEXT,                    -- what it does, in a sentence
  code_key TEXT                    -- tells whether it still has the code it was named for, from names/keys.py
) WITHOUT ROWID;
