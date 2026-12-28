I built `year-summary`, including closing a year, **except for clearing out undone purchases**. The work is committed as `c252ccd`; the type check passes and all 71 tests pass, including the Postgres ones.

**Not built: deleting undone purchases at close.** `docs/adr/0005` says no command removes a row for good, and the ticket says a ticket doesn't overrule a record. So closing a year deletes nothing: undone purchases stay, `undone` still counts them, and `redo` can still bring one back into a closed year.

You need to choose one:
1. **Keep it as it is now.**
2. **Keep the rows, but refuse `redo`** for purchases that were undone when the year closed. ADR 0005 stays as it is.
3. **Delete them, as the ticket says.** ADR 0005 has to change first, and earlier backup files would still contain the deleted rows.

**What works:**
- The summary gives the purchase and undone counts, the total and the per-person totals.
- After closing, adding a purchase dated in that year, or assigning or splitting one of its lines, returns `conflict`.
- Closing a year twice changes nothing, and closed years survive backup and restore.

**Choices I made where the ticket didn't say:**
- Closing applies to all currencies, not only the one in the command.
- `rule-apply` skips closed years.
- A waiting receipt dated in a closed year is listed as `failed` by `receipt-retry`, so it doesn't block the others.
- Returns, gift marks, undo, redo and duplicate answers still work in a closed year, so **its totals can still change**. Tell me if any of these should be refused.

I added ADR 0023 for closed years and updated ADR 0022 for the receipt case.

`QUESTIONS.md` has the full list, but it's **not in the commit**: this repo's `.git/info/exclude` ignores it, so I left it in the folder rather than forcing it in.