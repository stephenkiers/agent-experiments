I added `year-summary`, including `close`, except for one part you need to decide on. The type check passes, all 71 tests pass (the Postgres ones included), and the work is committed.

**Not built: clearing undone purchases.** The ticket says closing a year should delete its undone purchases from the database. `docs/adr/0005` says no command ever removes a row, and the ticket says a record wins over a ticket. So after closing:
- The undone purchases are still stored, and `undone` still counts them.
- `redo` can still bring one back into the closed year.

Your options are:
1. Change ADR 0005 to allow this deletion.
2. Keep the rows but mark them removed, so commands no longer see them.
3. Drop the clearing.

**What closing does now:**
- Adding a purchase dated in that year gives `conflict`, whether it is typed in or read from a receipt.
- Assigning or splitting a line from that year also gives `conflict`.
- The year is closed for every currency.

**Choices I made where the ticket didn't say** (please check these):
- `rule-apply` skips lines in closed years, since it would otherwise assign them.
- A waiting receipt dated in a closed year stops waiting and is listed under `failed`, with the reason kept.
- Returns, gift marks, `undo`, `redo` and `duplicate-resolve` still work in a closed year, so its summary can still change.

These questions are written up in `QUESTIONS.md`. **That file is not in the commit**, because your local `.git/info/exclude` lists it. To commit it anyway, run `git add -f QUESTIONS.md`.

The change also adds a database migration (`0009_closed_years.sql`), so run `./bin/engine migrate` on an existing database. I recorded the closed-year rules in a new ADR, `0023`, and updated `0022` for the receipt case.