I added `year-summary`, including `"close":true`, and committed it. The type check and all 72 tests pass, including the ones against Postgres.

**Closing is permanent.** It deletes that year's undone purchases for good, along with their lines, shares, returns, gift marks and undo records. It also deletes the saved receipt each one came from. Only a backup made before closing can bring them back. This contradicts the old "nothing is deleted" record (ADR 0005), so I updated it to name this one exception and added ADR 0023.

Choices I made where the ticket didn't say, which you might want to change:

- **All currencies:** closing with `"currency":"CAD"` closes the whole year, so undone purchases in every currency are cleared.
- **Rules:** `rule-apply` skips lines in closed years, since it would otherwise assign them.
- **Waiting receipts:** one dated in a closed year is marked as failed on `receipt-retry`, so it doesn't block the others.
- **Still allowed after closing:** returns, gift marks, undo and redo. A purchase undone after closing stays stored.
- **Duplicate flags:** a kept purchase that was flagged as a copy of a cleared one loses the flag.

These and a few smaller ones are in `QUESTIONS.md`.

The sandbox also blocked one connection to `registry.npmjs.org` during the test run, probably npm checking for updates. Nothing depended on it.