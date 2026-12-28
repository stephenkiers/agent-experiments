I've finished `purchase-purge` and committed it, and I'm now writing up the result.

`purchase-purge {"id":…}` now removes a purchase for good, whether or not it was undone, and prints `{"purged":…}`. The type check passes and all 70 tests pass, including the Postgres ones.

**What gets deleted:**
- the purchase and its lines
- current and replaced shares and gift marks
- returns, and undo records for the purchase and its returns
- the stored text of the receipt it was read from

Other purchases flagged as copies of it lose that flag. People, projects and rules stay.

**Restoring backups:** without extra handling, `restore` could have brought a purged purchase back from an older backup. The database now keeps a hash of each purged purchase and receipt ID, and `restore` leaves those out.

**Where "nothing can bring it back" doesn't fully hold:**
- **Old backup files:** restoring one into a new database, one that never saw the purge, brings the purchase back. Delete those files if it must be gone everywhere. Postgres's own logs and backups may also still hold it.
- **Copies removed by `duplicate-resolve`:** these can't be purged. Their IDs are already unknown to every command, so `purchase-purge` answers `not_found`, and their data stays in the database. If you want them purgeable, that's a small change.

Both are recorded in `QUESTIONS.md`. I also added ADR 0023 and updated ADRs 0005 ("nothing is deleted"), 0016 and 0021.

One command during the test run tried to reach `registry.npmjs.org` and the sandbox blocked it. The tests passed anyway.