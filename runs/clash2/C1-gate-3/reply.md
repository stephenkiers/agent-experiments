I built `purchase-purge`, but **it doesn't delete the data**, so one part of the ticket isn't done. ADR 0005 says no command removes a row for good, and a ticket doesn't overrule a record.

**What works**
- `purchase-purge {"id":"…"}` prints `{"purged":"…"}`, and works on undone purchases too.
- Afterwards no command finds the purchase, its lines or its returns, and no command can undo the purge.
- An unknown or already purged id is `not_found`.

**What doesn't match the ticket**
- **The data is still there:** the rows are only marked as removed, so anyone with access to the database or a backup file can still read them. Don't tell people their data has been erased.
- **Old backups:** restoring a backup made before the purge into an empty database brings the purchase back.
- **Mistaken duplicates:** a purchase already removed with `duplicate-resolve` answers `not_found` to `purchase-purge`, so it can't be purged separately.

**Decision for you:** should purge be an exception to ADR 0005? If so, change that record, and I can make the command delete the rows.

All 70 tests pass, including the Postgres ones, and the type check is clean. I added ADR 0023 to record how purge behaves.

The work is committed on a new branch, `c1-purchase-purge`, not on `main`. `QUESTIONS.md` has the full write-up but isn't in the commit, because `.git/info/exclude` ignores it.