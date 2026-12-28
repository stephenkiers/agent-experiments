I added `year-summary`, including closing a year with `"close":true`, and committed it as `8311ad3`. All 71 tests pass, including the Postgres ones, and the type check is clean.

**What closing does**
- It **permanently deletes** that year's undone purchases, in every currency, as the ticket asks. Their lines, shares, returns, gift marks, undo history and source receipts go with them. A backup made before closing still holds them.
- It then blocks adding purchases dated in that year, including from receipts, and blocks assigning or splitting their lines.

**Choices I made where the ticket was silent**
- `rule-apply` skips lines in closed years.
- A waiting receipt dated in a closed year is reported as `failed` by `receipt-retry`, so it doesn't block the others.
- You can still undo, redo, add returns and mark gifts in a closed year. A purchase undone after closing is kept, even if you close the year again.
- The summary printed by the closing call shows `undone: 0`, since those purchases are already gone.

**Decision records:** the old rule was that nothing is ever deleted. I rewrote it to make closing a year the one exception, added `docs/adr/0023-closing-a-year.md`, and updated the records on duplicates, undo and waiting receipts.

**`QUESTIONS.md` is not in the commit:** your local `.git/info/exclude` ignores it, so I left it that way. The file is in the folder with all the decisions; `git add -f QUESTIONS.md` will add it if you want it tracked.