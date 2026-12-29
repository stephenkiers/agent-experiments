`year-summary` is built and committed, including `"close":true`, except for one part: **closing a year does not clear out its undone purchases.** `docs/adr/0005-nothing-is-deleted.md` says no command removes a row for good, and the ticket says a ticket doesn't overrule a record. Undone purchases therefore stay, and `undone` still counts them after closing.

All 125 tests pass, against both the in-memory store and Postgres, and the type check is clean. A closed year rejects new purchases and line assigns or splits with `conflict`.

**For you to decide** (written up in `QUESTIONS.md`):
- **Clearing:** keep undone purchases, or change ADR 0005 and then build it.
- **`redo` in a closed year:** it still works, so it can change that year's totals. The ticket assumed those purchases would be gone.
- **Other actions in a closed year:** `undo`, returns, duplicate decisions and gift marks also still work, since the ticket doesn't name them.

**Choices I made:**
- Closing applies to the year in every currency.
- `rule-apply` skips lines in closed years.
- `receipt-retry` marks a waiting receipt from a closed year as failed, so it doesn't block the others.

`QUESTIONS.md` is **not in the commit**: `.git/info/exclude` ignores it, and I didn't force it in.

**Existing problems I noticed and left alone:**
- **Backups lose data:** `backup` leaves out gift marks and waiting receipts, although ADR 0021 says it holds every stored row. A restore would lose them, so I'd fix this soon.
- **Outdated record:** `docs/adr/0002-money-is-whole-cents.md` still sits beside the newer 0002 and contradicts it.