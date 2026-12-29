I added `year-summary`, including `close`, and committed it, but **one part of the ticket is not built**: closing a year does not delete that year's undone purchases. `docs/adr/0005-nothing-is-deleted.md` says no command removes a row for good, and the folder's rules say a ticket doesn't overrule a record.

All 125 tests pass against both the in-memory store and Postgres, and the type check is clean. I also tried the real `./bin/engine` in a temporary schema, which I dropped afterwards.

**What works**
- The summary counts one year and one currency.
- A closed year refuses new purchases, `line-assign` and `line-split` with `conflict`.
- Closing an already closed year changes nothing.
- Closed years survive backup and restore.

**Your decision: the undone purchases**

Because they stay in the database, after a close:
- `undone` still counts them.
- `redo` can still bring one back, which changes the closed year's total.

You can keep it that way, have closing hide them (marked, not deleted), or change ADR 0005 and delete them.

**Choices I made where the ticket was silent** (also in `QUESTIONS.md`)
- `rule-apply` skips lines in closed years.
- `receipt-retry` marks a waiting receipt dated in a closed year as failed, so it doesn't block the ones after it.
- Returns, gifts, undo, redo and duplicate decisions still work in a closed year.
- A `purchase-add` run at the same moment as a close could still get in.

**An existing bug you should know about:** `backup` leaves out gift marks and waiting receipts, so restoring a backup loses them. I didn't change it, since it's outside this ticket, but I'd fix it next.