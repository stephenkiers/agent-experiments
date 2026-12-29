I built who paid and who owes whom, and committed it as `6fd3ac8`. The type check is clean and all 88 tests pass, including the Postgres ones.

- **`purchase-add`** now takes `paid_by`, and purchases print it (`null` if nobody was named).
- **`owes`** uses the same per-person amounts as `totals`, including tax, tip, discounts and returns. Each pair of people is netted to one entry, and undone purchases are left out.
- **`settle`** records a repayment and lowers what `owes` shows.

It needs a new migration (`0012`), so run `./bin/engine migrate` on an existing database. I also added ADR 0026. The ticket didn't clash with any existing record.

The ticket left these open, so check my choices:
- **Paying too much:** `settle` accepts more than is owed, and `owes` then shows the difference the other way round.
- **Mistakes:** a repayment can't be undone. Settling the same amount in the opposite direction cancels it out.
- **Setting the payer:** you can only do this in `purchase-add`. Existing purchases and receipts read with `receipt-read` have no payer, so they create no debt.
- **Project and unassigned amounts:** nobody owes these, so the payer covers them.

These are written up in `QUESTIONS.md`, which is in the folder but not in the commit because `.git/info/exclude` excludes it. An earlier commit message mentions a tax-exemption question in that file, but the file wasn't there when I started, so the new one holds only this ticket's questions.