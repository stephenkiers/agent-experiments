CREATE TABLE gifts (
  seq BIGSERIAL UNIQUE, id TEXT PRIMARY KEY, line_id TEXT NOT NULL REFERENCES lines (id),
  to_person_id TEXT NOT NULL REFERENCES people (id), occasion TEXT,
  removed_at TEXT, removed_why TEXT, created_at TEXT NOT NULL
);
