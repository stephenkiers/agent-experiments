-- One row each time a purchase, return or rule is undone. redone_at is set when it is brought back.
CREATE TABLE undos (
  seq BIGSERIAL UNIQUE, id TEXT PRIMARY KEY, kind TEXT NOT NULL, subject_id TEXT NOT NULL,
  why TEXT, undone_at TEXT NOT NULL, redone_at TEXT
);
