CREATE TABLE people (
  seq BIGSERIAL UNIQUE, id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE projects (
  seq BIGSERIAL UNIQUE, id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE purchases (
  seq BIGSERIAL UNIQUE, id TEXT PRIMARY KEY, merchant TEXT NOT NULL, date TEXT NOT NULL,
  currency TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE lines (
  seq BIGSERIAL UNIQUE, id TEXT PRIMARY KEY, purchase_id TEXT NOT NULL REFERENCES purchases (id),
  position INTEGER NOT NULL, description TEXT NOT NULL, quantity INTEGER NOT NULL,
  amount BIGINT NOT NULL CHECK (amount >= 0)
);
-- Who or what a line is for. A share that is replaced is marked, not deleted.
CREATE TABLE shares (
  seq BIGSERIAL UNIQUE, id TEXT PRIMARY KEY, line_id TEXT NOT NULL REFERENCES lines (id),
  position INTEGER NOT NULL, person_id TEXT REFERENCES people (id), project_id TEXT REFERENCES projects (id),
  amount BIGINT NOT NULL CHECK (amount >= 0),
  replaced_at TEXT, replaced_why TEXT, created_at TEXT NOT NULL,
  CHECK ((person_id IS NULL) <> (project_id IS NULL))
);
-- Things the engine decided by itself, with what decided them and why.
CREATE TABLE decisions (
  seq BIGSERIAL UNIQUE, id TEXT PRIMARY KEY, kind TEXT NOT NULL, subject_id TEXT NOT NULL,
  decided_by TEXT NOT NULL, reason TEXT NOT NULL, created_at TEXT NOT NULL
);
