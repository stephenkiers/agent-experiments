`purchase-purge {"id":"<purchase id>"}` is built and committed. It prints `{"purged":"<id>"}`, or `not_found` for an unknown id. The type check and all 70 tests pass, including tests that run the real command line against Postgres.

**What gets deleted:** the purchase, its lines, current and replaced shares and gift marks, returns, and undo records. Two less obvious things go too:
- the stored text of a receipt that waited for its reader and became this purchase
- the "duplicate of" flag on any later copy that pointed to it (the copy itself stays)

**One limit on "nothing can bring it back":** backup files made before a purge still contain the purchase. The database keeps only the purged IDs, so `restore` into this database leaves those purchases out. Restoring an old file into a different or wiped database would bring them back. The original receipt files on disk aren't touched either. If something has to be gone everywhere, delete the old backups and receipt files, then make a new backup.

**Choices I made that you might change** (the first two are in `QUESTIONS.md`, along with the backup and receipt points):
- A purchase already removed by `duplicate-resolve` can still be purged, although other commands don't find it. Otherwise its data could never be deleted.
- Purging an original doesn't re-compare its copies with each other.
- The old rule "nothing is deleted" (ADR 0005) now names purge as the one exception. I renamed that record, added ADR 0023, and updated ADRs 0016, 0021 and 0022.

This adds a database migration (`0009_purge.sql`), so run `./bin/engine migrate` on an existing database before using the new command. I tested in temporary schemas and didn't migrate the main one.