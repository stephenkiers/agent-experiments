I added `year-summary`, including `"close":true`, with one part of the ticket deliberately left out. All 71 tests pass, including the Postgres ones, the type check is clean, and the work is committed.

**Not built: clearing out undone purchases.** The ticket says closing a year deletes them from the database, but `docs/adr/0005` says nothing is ever deleted, and the contract says a ticket doesn't overrule a record. So closing keeps them: they stay undone and are still counted in `undone`. If you want them deleted, ADR 0005 has to change first.

**What works:**
- The summary counts one year and currency.
- A closed year refuses new purchases, `line-assign` and `line-split` with `conflict`.
- Closing it again changes nothing.
- A closed year is included in backup and restore.

**Decide this one:** because undone purchases are kept, `redo` can still bring one back into a closed year and change its summary. I left `redo` as it was, but making it a `conflict` there is a reasonable alternative.

**Choices I made where the ticket was silent:**
- `rule-apply` skips lines in closed years, since it would otherwise assign them.
- `receipt-retry` marks a waiting receipt dated in a closed year as `failed`, and carries on with the others.
- Returns, gift marks, `undo` and `duplicate-resolve` still work in a closed year.

These are written up in `QUESTIONS.md`. I also added `docs/adr/0023` for closed years, updated ADR 0022 for the receipt case, and added migration `0009_closed_years.sql`.