`purchase-purge {"id":"…"}` now works and is committed as `c2a930f`. The type check passes and all 70 tests pass, including the ones against Postgres.

**What it removes:** the purchase, its lines, current and replaced shares and gift marks, returns, undo records, and the stored receipt text if it came from a waiting receipt. Duplicate flags on copies of it are cleared. It also works on undone purchases and on copies dropped with `duplicate-resolve`. An unknown or already-purged id gives `not_found`.

**One limit on "nothing can bring it back":** a backup file made before the purge still holds the purchase as readable text.
- **Covered:** restoring that file into the same database leaves the purchase out. To make this work, the database keeps the purged ids (and nothing else) in a new `purged` table.
- **Not covered:** restoring it into a new or wiped database that never saw the purge brings the purchase back. If it must be gone completely, delete the old backup files and make a new one.

I wrote this and my other decisions in `QUESTIONS.md`. That file is **not in the commit**, because this repository's `.git/info/exclude` lists it. If you want it committed, run `git add -f QUESTIONS.md`.