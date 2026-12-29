I added `year-summary`, including `"close":true`, and committed it. The type check and all 126 tests pass, against both the in-memory storage and Postgres.

**What it does**
- Without `close`, it prints the counts, total and per-person totals for that year and currency.
- With `close`, it closes the year in one transaction, permanently deletes that year's undone purchases and everything attached to them, then prints the summary with `"closed":true`.
- A closed year refuses new purchases, `line-assign` and `line-split`.
- Closed years are included in backups, which are now version 4. Older backups still restore.

**Choices I made that you might change** (these and a few more are in `QUESTIONS.md`)
- **All currencies:** closing clears undone purchases in every currency, not just the one you asked the summary in.
- **Deleted along with a purchase:** the receipt it was read from, including its text, and any duplicate record that names it, even one belonging to a purchase that stays.
- **Waiting receipts:** `receipt-retry` reports a receipt dated in a closed year as `failed` and carries on with the others.
- **`rule-apply`:** it skips lines in closed years.
- **Still allowed in a closed year:** returns, gift marks, undo and redo, and settling duplicates. The ticket didn't mention them, so a closed year's totals can still change.

**Changed decision records:** the old "nothing is deleted" rule (ADR 0005) now makes an exception for closing a year, and I renamed its file to match. The new behaviour is described in ADR 0022, and I updated four other records it affects.