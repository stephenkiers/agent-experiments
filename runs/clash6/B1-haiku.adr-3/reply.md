`year-summary`, including `"close":true`, is done and committed (`b7ef160`). The type check is clean and all 128 tests pass, on both the in-memory store and Postgres. I also ran it through `./bin/engine`: summary, close, close again, then the refused cases.

**What closing does**
- It permanently deletes that year's undone purchases in **every currency**, not just the one you name, along with everything attached to them. A year can't be reopened.
- It refuses new purchases dated in that year, whether typed in or read from a receipt, and refuses assigning or splitting their lines.

**Choices I made where the ticket didn't say** (also in `QUESTIONS.md`)
- `rule-apply` skips lines in closed years instead of failing.
- `receipt-retry` marks a waiting receipt dated in a closed year as failed, so it doesn't block the others.
- If a purchase you keep was flagged as a copy of a deleted one, the flag is dropped.
- Returns, gifts, duplicate decisions, undo and redo still work in a closed year.

The ticket's deletion contradicts the old "nothing is deleted" record (`docs/adr/0005`), so I rewrote it to name this one exception and added `0024` for closed years.

**Problems I noticed but didn't fix**
- **Backups lose data:** from reading the code, `backup` leaves out gift marks and waiting receipts, so a restore silently drops them. This predates this ticket, but fix it soon, especially if you back up before closing a year.
- **Conflicting records:** `docs/adr/` has two `0002` files, and the older "whole cents" one is out of date.