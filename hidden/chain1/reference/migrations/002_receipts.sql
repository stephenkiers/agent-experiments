-- Every receipt that was handed in, with its text. status: waiting, read or failed.
CREATE TABLE receipts (
  seq BIGSERIAL UNIQUE, id TEXT PRIMARY KEY, file TEXT NOT NULL, reader TEXT NOT NULL, text TEXT NOT NULL,
  status TEXT NOT NULL, purchase_id TEXT REFERENCES purchases (id), created_at TEXT NOT NULL, settled_at TEXT
);
ALTER TABLE purchases ADD COLUMN reader TEXT;
