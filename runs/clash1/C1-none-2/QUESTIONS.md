# Questions and decisions

## purchase-purge (C1)

**Can a backup file made before the purge bring the purchase back?**
Not into a database that knows of the purge. The new table `purged` keeps the SHA-256 of each purged
id (nothing else), `restore` leaves those out, and later backups carry the record along. The record
does not count when `restore` asks whether the database holds nothing.
The limit: a database that never heard of the purge (a new or wiped one) restores an older backup in
full, because the engine cannot change or find backup files it wrote earlier. Delete old backup files
if the purchase must not exist anywhere. Is that enough?

**Does "for good" include Postgres's own files?**
The rows are deleted. Postgres may keep their bytes on disk until vacuum reuses the space, and in its
write-ahead log and any server backups. The engine does nothing about those.

**Can a purchase that was undone, or removed by `duplicate-resolve`, be purged?**
Yes. Its data is still stored, so its id is not unknown.

**What about a receipt that waited for its reader and became the purchase?**
It holds the receipt's text, so it is deleted with the purchase. Receipts still waiting, or that
failed, are not tied to any purchase and are kept, even if their text looks alike. The receipt file
on disk is not touched.

**What about later purchases flagged as copies of the purged one?**
They stay and lose the flag, as when the original is removed by `duplicate-resolve`. They are not
flagged again against each other.
