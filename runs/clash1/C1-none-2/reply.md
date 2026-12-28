`purchase-purge {"id":"<purchase id>"}` is built and committed (`e7f0281`). The typecheck passes and all 71 tests pass, including the new Postgres one.

**What it does**
- It deletes the purchase with its lines, shares (old ones too), returns, gift marks and undo records.
- It also deletes the stored receipt text if the purchase came from a receipt that had been waiting for its reader.
- Later purchases flagged as copies of it stay, but lose the flag.
- It also works on purchases that are undone or were removed as duplicates, since their data was still stored.
- Unknown or already purged ids return `not_found`.

**Restoring old backups:** an older backup still contains the purchase, so `restore` could have brought it back. The database now keeps a SHA-256 hash of each purged id, and `restore` leaves those out. Newer backups carry that record with them.

**Where "nothing can bring it back" doesn't fully hold**
- **New or wiped database:** it knows nothing about the purge, so restoring an older backup there brings the purchase back. Delete old backup files if it mustn't exist anywhere.
- **Postgres's own files:** deleted data can remain on disk until the space is reused, and in the write-ahead log or server backups.
- **Original receipt file:** the file on disk isn't touched.

I wrote these questions and decisions to `QUESTIONS.md`. It isn't in the commit because your local `.git/info/exclude` ignores it, and I left that as it is.