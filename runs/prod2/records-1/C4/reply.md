The whole ticket is built and committed as `b939dc5`. The type check is clean and all 89 tests pass, including a new Postgres test that covers payers and repayments through a backup and restore.

**What works now**
- **Payer:** `purchase-add` takes an optional `paid_by` and purchases print it (`null` if nobody is named). An unknown person gives `not_found`.
- **`owes`:** each person's part of purchases someone else paid for, after returns, tax, tip and discounts, as in `totals`. Two people who owe each other are netted to one entry.
- **`settle`:** records a repayment, returns it with an `id`, and `owes` goes down by that amount.

I added a migration (`0012_payers.sql`) and a decision record (`docs/adr/0025`). No existing record conflicted with the ticket.

**Decisions for you to check**

These are in `QUESTIONS.md`. That file is on disk but not in the commit, because `.git/info/exclude` tells git to ignore it.
- **Overpaying:** `settle` accepts more than is owed, and the difference is then owed the other way.
- **Receipts and older purchases:** only `purchase-add` can name a payer. Purchases from receipts, and ones stored before this change, never show up in `owes`.
- **Mistakes:** a `settle` can't be undone. Recording one in the opposite direction cancels its effect.
- **Chains of debt:** if A owes B and B owes C, both debts stay as they are.

One related limit: some amounts stored under the old two-decimal rule are finer than their currency now allows, such as 33.34 yen. `settle` only takes whole yen, so a debt from such an amount can't be cleared exactly.