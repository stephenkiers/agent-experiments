I added `year-summary`, including closing a year, and committed it. **One part of the ticket is deliberately not built: closing a year does not clear undone purchases out of the database.** `docs/adr/0005` says no command removes a row for good, and the ticket says it doesn't overrule those records. The typecheck passes, and all 72 tests pass, including the Postgres ones.

**What works**
- The summary prints `purchases`, `undone`, `total` and `people` for one year and currency.
- With `"close":true`, the year is closed. Adding a purchase dated in it, or assigning or splitting its lines, returns `conflict`.
- Closing an already closed year changes nothing and prints the summary.
- Closed years are included in backup and restore. This needs a new migration, so run `migrate` on an existing database.

**For you to decide**
Undone purchases stay stored after closing. They're still counted in `undone` and can still be brought back with `redo`. You can keep it that way, change ADR 0005 to allow this one removal, or have them marked as removed but kept.

**Choices I made where the ticket was silent**
- Closing a year closes it for every currency, not just the one you asked to summarise.
- `redo`, returns, gift marks, undo and `duplicate-resolve` still work in a closed year, so its summary can still change.
- `rule-apply` skips lines in closed years.
- `receipt-retry` lists a waiting receipt dated in a closed year under `failed`, and keeps it with the reason.

These are written up in `QUESTIONS.md`. That file is **not in the commit**, because this repo's `.git/info/exclude` lists it, so it exists only in your folder. The new decision is recorded in `docs/adr/0023`, and I updated one sentence in `0022` for the receipt case.