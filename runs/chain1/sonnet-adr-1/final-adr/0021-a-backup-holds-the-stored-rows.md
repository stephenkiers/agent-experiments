# 0021 A backup holds the stored rows

A backup is one JSON file: a format name and version, a SHA-256 of the contents, which storage
wrote it, the migrations it had had, and every stored row, replaced and undone ones included. The
storage makes and reads it, so restoring keeps ids, times and order without the core knowing the
tables. Postgres rows are kept as the JSON text Postgres wrote, which keeps large numbers exact.

Restore accepts an undamaged file from the same kind of storage with no unknown migration, into a
store that holds nothing, in one transaction. The digest finds damage; it does not prove who wrote
the file.

A later migration must keep older backups restorable: a new table goes into the list in
`postgres-backup.ts` (a test checks this), and since a row from an older file gets NULL, not the
default, in a new column, a migration that adds or rewrites data must say how restore does the same.

The whole backup is held in memory, which limits it to a few hundred megabytes.
