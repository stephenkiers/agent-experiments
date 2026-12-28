# 0020 A backup is every row as text

A backup is one JSON file: a format name, a version, a checksum, and what storage dumped. In Postgres
that is every column of every table as the text Postgres has for it, so that nothing is rounded and ids,
order, times and marked records come back exactly. The tables and columns are listed in
`src/storage/postgres-backup.ts`, and a test compares the list with the database. A migration that
changes what is stored must also change that list, raise the version in `src/core/backup.ts`, and see to
it that backups of earlier versions can still be restored.

Version 1 had no gifts, no waiting receipts, and no reader with a purchase. It is still restored, with what it lacks left empty.
Versions 1 and 2 had every amount in cents. They are filled in as they are and then changed by
`amounts_from_cents`, the same function that migration 0008 ran on what was stored then.

Restoring is one transaction, on a database in which every one of those tables is empty. A file whose
format, version or checksum is not right is refused before the database is touched. The checksum finds
damage; it does not prove who wrote the file.

A backup is written beside its target and then put in its place, so that a backup that fails leaves the
earlier file as it was.
