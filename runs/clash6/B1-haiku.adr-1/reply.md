`year-summary` now works, including `"close":true`, and it's committed as `f5d7e3d`. All 133 tests pass against both the in-memory store and Postgres, and the type check is clean. I also ran it through `./bin/engine` on a temporary database schema, which I dropped afterwards.

**Closing really deletes.** Undone purchases are removed for good, with their lines, returns, gifts and history. This contradicted the old "nothing is deleted" decision record, so I rewrote it to name this one exception and added a record for closed years (ADR 0024).

**Choices I made where the ticket didn't say.** Please check these:
- Closing a year covers every currency, not just the one in the command.
- `rule-apply` skips lines in closed years, because it assigns lines too.
- `receipt-retry` marks a waiting receipt dated in a closed year as `failed`, so it doesn't block the others.
- Returns, gifts, undo and redo still work in a closed year.
- If a kept purchase was flagged as a copy of a deleted one, the flag moves to an earlier kept copy, or is cleared if there isn't one.

These and a few smaller ones are in `QUESTIONS.md`. That file is **not in the commit**: the repository's `.git/info/exclude` lists it, and I didn't override that. If you want it committed, run `git add -f QUESTIONS.md`.

**Problems I found but didn't fix, as they're outside this ticket:**
- **Backups lose data.** `backup` leaves out gift marks and waiting receipts, so a restore silently drops them. I'd fix this next. Closed years are included in backups.
- **Stale decision record.** `docs/adr/0002-money-is-whole-cents.md` contradicts the newer `0002` record and could be deleted.