I added `year-summary`, including `close`, and committed it, with one part deliberately left out. The type check passes and all 71 tests pass, including the Postgres ones.

**Not built: deleting undone purchases.** The ticket says closing a year clears them from the database, but `docs/adr/0005-nothing-is-deleted.md` forbids removing rows, and the ticket says it doesn't overrule a record. So closing keeps them, which means:
- The summary still counts them under `undone`.
- `redo` can still bring one back, even in a closed year, which changes that year's totals.

**Your decision:**
1. Keep it as it is.
2. Keep the rows, but block `redo` for purchases that were undone when the year closed.
3. Change ADR 0005 and delete them. Only a backup could get them back.

**What closing does:** no new purchases can be added to that year, by hand or from a receipt, and its lines can't be assigned or split.

**Choices I made where the ticket didn't say:**
- Closing a year applies to every currency, and there is no way to reopen it.
- `rule-apply` skips lines in closed years.
- A waiting receipt dated in a closed year is reported as `failed` by `receipt-retry`, and the other receipts are still added.
- Returns, gift marks, undo, redo and duplicate resolution still work in a closed year.

I recorded the behaviour in a new record, `docs/adr/0023-a-closed-year-takes-no-new-purchase.md`, and added a database migration for closed years, which backups include.

**`QUESTIONS.md` is not in the commit.** It's in the folder with the clash and these choices, but `.git/info/exclude` tells git to ignore it. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.