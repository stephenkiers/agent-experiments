I added `year-summary`, including `close`, and committed it. One part of the ticket is deliberately not built. Types check and all 71 tests pass, including the Postgres ones.

**Decision for you: closing does not clear out undone purchases.** The ticket asks for them to be deleted, but `docs/adr/0005` says no command removes a row for good, and the ticket says a record wins in that case. As a result, after a close:
- the undone purchases are still stored and still counted in `undone`;
- `redo` can bring one back into the closed year, though its lines then can't be assigned or split.

`QUESTIONS.md` lists your options: leave it as is, hide those purchases without deleting them, block `redo` in closed years, or change the record and delete them.

**What closing does:**
- It applies to the year in every currency, and nothing reopens it.
- Adding a purchase dated in that year, or assigning or splitting its lines, returns `conflict`.
- `rule-apply` skips those lines.
- A waiting receipt dated in that year is marked failed by `receipt-retry`, so it doesn't block the others.

**What still works in a closed year:** returns, gift marks, `undo`, `redo` and resolving duplicates, because the ticket doesn't forbid them. This means a closed year's totals can still change, so tell me if "put away" should freeze them.

I also added ADR 0023 for closed years and updated ADR 0022 for the receipt case. These and my other judgement calls are worth a quick read in `QUESTIONS.md`.