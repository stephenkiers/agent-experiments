# Questions and decisions (T8)

Nobody was available to answer during this work, so these are the points the ticket left open,
with what was decided for each.

1. **Purchases added before T8 that came through `receipt-read`.** The database does not record
   which reader they came through, so their `reader` is `null`, the same as a typed-in purchase.
   Decided: leave them `null` rather than guess. A backfill to `"plain"` would also mislabel any
   typed-in purchase, so it was not done. Question: should old `receipt-read` purchases show
   `"plain"`?

2. **`"reader": null` in `receipt-read`.** The ticket says no `reader` (or the plain reader) is
   used. Decided: an absent `reader` means `plain`, and any value that is not `"plain"` or
   `"columns"`, including `null`, is `invalid_input`. Question: should an explicit `null` also
   mean `plain`?

3. **What counts as "the reader cannot make sense of" the text on `receipt-retry`.** Decided: any
   `invalid_input` raised while reading or adding the receipt counts. That includes a bad date or
   currency in the text, not only a layout error. Each such receipt is rolled back on its own (a
   savepoint), so nothing from it stays, and it is reported under `failed`.

4. **Strictness of the `columns` layout.** Decided:
   - the header has exactly three `|` fields, and each item and the `TOTAL` line exactly three or
     two fields;
   - `TOTAL` must be spelled exactly `TOTAL` (capitals) and must be the last non-empty line;
   - at least one item line is required;
   - quantity must be digits only, 1 or more;
   - `TOTAL` must equal the sum of the item amounts, compared in cents.

5. **Quantity and the amount.** In `columns`, the amount on an item line is the amount for the
   whole line (the same meaning as `plain`), not the price per unit. The `TOTAL` check uses those
   line amounts.

6. **A failed `receipt-read` that leaves a waiting receipt.** This is the only failure that keeps
   changes. Implemented with an `EngineError` flag that makes `withTx` commit before the error is
   printed. Other failures still roll back.

7. **`reader-list` before migrate.** It requires the schema, like every command except `migrate`,
   because the contract says no command runs before `migrate`.
