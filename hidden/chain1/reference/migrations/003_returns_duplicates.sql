CREATE TABLE returns (
  seq BIGSERIAL UNIQUE, id TEXT PRIMARY KEY, line_id TEXT NOT NULL REFERENCES lines (id),
  amount BIGINT NOT NULL CHECK (amount > 0), date TEXT NOT NULL, created_at TEXT NOT NULL
);
ALTER TABLE purchases ADD COLUMN duplicate_of TEXT REFERENCES purchases (id);
ALTER TABLE purchases ADD COLUMN removed_at TEXT;
ALTER TABLE purchases ADD COLUMN removed_why TEXT;
