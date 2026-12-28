# Questions and decisions

## C1: purge

**"Nothing can bring it back": what about backup files made before the purge?**
`restore` would have brought the purchase back. The engine now keeps the ids of what was purged
(table `purged`; ids only, nothing that was on the purchase), and `restore` leaves those out. Such
ids do not count as "something stored", so they do not block a restore.

This has a limit that the engine cannot close: **a backup file made before the purge still holds
the purchase as readable text.** Restoring it into a different or wiped database, which has never
heard of the purge, brings the purchase back. To close this, delete the old backup files and make a
new one. Should the engine do more (for example, record where backups were written)?

**Can a purchase dropped by `duplicate-resolve` (`keep: false`) be purged?**
No other command shows it, but it is still stored, so yes. It is not `not_found`.

**Receipts.** A waiting receipt that became the purchase holds the whole text of the receipt, so it
is purged too. Other receipts are left alone, even with the same content, including ones still
waiting: they can still become purchases. The receipt file the caller gave is not touched.

**Copies of a purged purchase** lose their duplicate flag, as they already do when the original is
removed. Several copies of it are not flagged against each other again.

**What "from the database" covers.** The rows are deleted. Postgres may keep the bytes on disk
until it reuses or vacuums the space, and its own logs or server-level backups are outside the
engine.
