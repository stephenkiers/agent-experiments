CREATE TABLE rules (
  seq BIGSERIAL UNIQUE, id TEXT PRIMARY KEY, match TEXT NOT NULL,
  person_id TEXT REFERENCES people (id), project_id TEXT REFERENCES projects (id), created_at TEXT NOT NULL,
  CHECK ((person_id IS NULL) <> (project_id IS NULL))
);
ALTER TABLE shares ADD COLUMN decided_by TEXT NOT NULL DEFAULT 'hand';
ALTER TABLE shares ADD COLUMN rule_id TEXT REFERENCES rules (id);
