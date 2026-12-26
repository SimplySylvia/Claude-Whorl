-- The map of one repo, as scripts write it. Agents only read these tables.

CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;

-- Every file the map is made from, by git's hash of what it holds.
CREATE TABLE files (
  path TEXT PRIMARY KEY,
  blob TEXT NOT NULL,
  kind TEXT NOT NULL,              -- ts, tsx, or settings for package.json, tsconfig.json, Dockerfile and such
  broken INTEGER NOT NULL          -- 1 when some of it couldn't be read
) WITHOUT ROWID;

-- What the calls in a file rest on. `path` may not exist: then the answer changes when it appears.
CREATE TABLE depends (
  file TEXT NOT NULL,
  path TEXT NOT NULL,
  PRIMARY KEY (path, file)
) WITHOUT ROWID;

CREATE INDEX depends_by_file ON depends (file);

-- The files that a file needs once it runs. Imports of types alone aren't here.
CREATE TABLE needs (
  file TEXT NOT NULL,
  number INTEGER NOT NULL,         -- its place among those of the file
  to_file TEXT NOT NULL,
  use TEXT NOT NULL,               -- load, later, passes or runs, as facts/needs.py says
  line INTEGER NOT NULL,
  PRIMARY KEY (file, number)
) WITHOUT ROWID;

-- What the settings files hold.
CREATE TABLE settings (
  path TEXT PRIMARY KEY,
  text TEXT NOT NULL
) WITHOUT ROWID;

CREATE TABLE nodes (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,              -- function
  file TEXT NOT NULL,
  name TEXT NOT NULL,              -- <file> is the code outside every function
  hash TEXT NOT NULL,              -- changes when the code does, not when it moves
  async INTEGER NOT NULL,
  generator INTEGER NOT NULL,      -- 1 for function*
  first_line INTEGER NOT NULL,
  last_line INTEGER NOT NULL,
  around TEXT,                     -- the function it is made in. NULL for <file>
  loop INTEGER,                    -- the number of the loop it is made in, there
  handed INTEGER                   -- the number of the call it is handed to, there
) WITHOUT ROWID;
CREATE INDEX nodes_by_around ON nodes (around) WHERE around IS NOT NULL;
CREATE INDEX nodes_by_file ON nodes (file);

-- One row for each call in the code, in the order they are written.
CREATE TABLE calls (
  caller TEXT NOT NULL,            -- a node
  number INTEGER NOT NULL,
  name TEXT NOT NULL,              -- as written: stripe.charges.create
  how TEXT NOT NULL,               -- call, new or jsx
  await INTEGER NOT NULL,
  loop INTEGER,                    -- the number of the loop it is in, in the caller
  line INTEGER NOT NULL,
  leads TEXT NOT NULL,             -- function, value, package, builtin or unresolved
  to_node TEXT,                    -- the function, when it is known
  to_file TEXT NOT NULL,           -- the file of a function or a value
  to_name TEXT NOT NULL,           -- the function, value, package or builtin, or why it is unresolved
  found TEXT NOT NULL,             -- syntax, or annotation when the stated type of a field was used
  PRIMARY KEY (caller, number)
) WITHOUT ROWID;
CREATE INDEX calls_by_target ON calls (to_node) WHERE to_node IS NOT NULL;

CREATE VIEW edges AS
  SELECT caller AS from_node, to_node, CASE await WHEN 1 THEN 'async_call' ELSE 'call' END AS kind,
         'static' AS source, found, count(*) AS count
  FROM calls WHERE to_node IS NOT NULL GROUP BY caller, to_node, await, found;

-- What a person says about a rule in the code: // whorl-ignore WH004: reason="kept for a demo"
CREATE TABLE notes (
  file TEXT NOT NULL,
  first_line INTEGER NOT NULL,
  last_line INTEGER NOT NULL,
  rules TEXT NOT NULL,             -- JSON: the ids it names
  reason TEXT NOT NULL             -- empty when it gives none
);
CREATE INDEX notes_by_file ON notes (file);

-- What a rule saw in the code that the rest of the map doesn't hold.
CREATE TABLE clues (
  rule TEXT NOT NULL,
  node TEXT NOT NULL,              -- the function it is in
  number INTEGER NOT NULL,         -- its place among everything the rules saw in the file
  loop INTEGER,                    -- the number of the loop it is about, in that function
  data TEXT NOT NULL,              -- JSON: what it saw, in the rule's own words
  lines TEXT NOT NULL,             -- JSON: the lines it is about
  leads TEXT NOT NULL,             -- JSON: where each name in it leads: as `leads`, `to_node`, `to_file`, `to_name` of a call
  PRIMARY KEY (rule, node, number)
) WITHOUT ROWID;
CREATE INDEX clues_by_node ON clues (node);

-- The picture of each function that was drawn before. It goes when its file's rows do, or a recursion through it changes.
CREATE TABLE drawings (
  node TEXT PRIMARY KEY,
  picture TEXT NOT NULL            -- JSON, as layout/function.py makes it
) WITHOUT ROWID;

CREATE TABLE loops (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,              -- iteration, retry, poll, pagination, recursion or other
  node TEXT NOT NULL,              -- the function it is in, or the first one of a recursion
  number INTEGER,                  -- its number there. NULL for a recursion
  inside INTEGER,                  -- the number of the loop around it
  written TEXT,                    -- for, for-of, for-in, while or do. NULL for a recursion
  async INTEGER NOT NULL,
  hash TEXT NOT NULL,              -- changes when its code does, not when it moves. Empty for a recursion
  dead TEXT NOT NULL,              -- JSON: the code in it that can never run, why, and where
  first_line INTEGER,
  last_line INTEGER,
  blocks TEXT NOT NULL,            -- JSON: its blocks and the ways between them, with lines
  circle TEXT NOT NULL             -- JSON: for a recursion, the functions on a shortest way round
) WITHOUT ROWID;
CREATE INDEX loops_by_node ON loops (node);
