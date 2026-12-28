`year-summary` is in place, including `"close":true`, and committed as `a4590c2`. All 72 tests pass, including the Postgres ones, and the typecheck is clean.

**Closing deletes data for good.** It removes the year's undone purchases and everything attached to them, as the ticket asks. Only an earlier backup still has them. The old decision record said no command ever deletes a row, so I rewrote it to name this exception and added `docs/adr/0023-a-closed-year.md`.

The ticket left some things open. These are my choices, also recorded in `QUESTIONS.md`:

- **All currencies:** closing with `"currency":"CAD"` closes the whole year and clears its undone purchases in every currency.
- **What still works in a closed year:** returns, gift marks, undo, redo and duplicate answers. So a purchase undone after closing is kept and shows in `undone`.
- **Automatic rules:** `rule-apply` skips lines in closed years, because it assigns them.
- **Receipts:** a stored receipt is deleted along with its purchase. One still waiting for a closed year is reported as `failed` on retry, so it doesn't block the others.
- **Duplicate flags:** if a kept purchase was flagged as a copy of a deleted one, the flag is removed.