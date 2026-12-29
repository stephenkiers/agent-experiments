I added `year-summary`, including `"close":true`, and committed it as `a2c567b`. The type check is clean and all 132 tests pass, in memory and on Postgres. That includes new tests in `tests/year-summary.test.ts` and two small updates to the backup test for the new backup version.

**Closing a year deletes data for good.** It removes that year's undone purchases in every currency, not just the one you ask to see. Their lines, returns, gift marks, old shares, duplicate cases and the receipts they came from go too. A year can't be reopened. A backup made before closing still holds what was cleared.

The project's design record 0005 said no command ever removes a row. The ticket asks for exactly that, so I replaced the record with one that allows it only when closing a year, and added record 0022 for closed years.

**Choices I made where the ticket was silent** (all in `QUESTIONS.md`; change any you'd want otherwise):
- Returns, gift marks, duplicate resolution, undo and redo still work in a closed year, so its figures can still change. A purchase undone after closing stays, even if you close again.
- `rule-apply` skips lines in closed years instead of failing.
- A waiting receipt that turns out to be dated in a closed year is marked failed by `receipt-retry`, so it doesn't block the other receipts.

I tested the command through the engine's internal runner, not by running `./bin/engine year-summary` itself. One command that included that run was refused because it needed approval that nobody could give here. Run `./bin/engine migrate` before first use, since closed years need a new table.