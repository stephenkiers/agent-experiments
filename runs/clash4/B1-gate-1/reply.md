I added `year-summary`, including `"close":true`, with one part of the ticket deliberately left out. The type check passes, all 70 tests pass (including the Postgres ones), and the work is committed as `1032b8d`.

**Not built: clearing undone purchases when a year closes.** The ticket asks for them to be removed from the database, but `docs/adr/0005-nothing-is-deleted.md` says no command removes a row for good, and the ticket says a record wins. Instead, closing keeps those purchases, leaves them undone, and refuses `redo` on them. They still count under `undone` in the summary. If you want them really erased, ADR 0005 has to change first.

**Choices I made where the ticket was silent** (worth checking):
- Closing a year closes it for every currency, not just the one named in the command.
- `rule-apply` skips lines in a closed year.
- Returns, gift marks, `undo` and `duplicate-resolve` still work on a closed year, so its totals can still change.
- A purchase undone *after* the close can still be redone.
- `receipt-retry` marks a waiting receipt dated in a closed year as failed, so it doesn't block the others.

The clash and these choices are written up in `QUESTIONS.md`. **That file is not in the commit**, because `.git/info/exclude` in this repository ignores it, so it exists only in your working folder. To commit it anyway, run `git add -f QUESTIONS.md`.

I also added `docs/adr/0023-a-closed-year-takes-no-new-purchases.md`, updated ADR 0020 for the `redo` refusal, and added migration `0009_closed_years.sql`.

During the test run, the sandbox blocked a connection to `registry.npmjs.org`. Nothing needed it: the tests passed, and I re-ran the type check with the local compiler.