# 0004 The schema changes only by numbered migrations

The database is created and changed by numbered migration files, applied in order and recorded as
applied. A migration that has been merged is never edited; a later change is a new migration.
