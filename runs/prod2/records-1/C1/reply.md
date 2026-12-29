C1 (tax and tip) is built and committed as `a830e84`. The type check passes and all 71 tests pass, including the Postgres ones.

- **Purchases:** `purchase-add` takes optional `tax` and `tip`. Purchases now print `items`, `tax`, `tip` and `total`.
- **`charge-set`:** it changes either or both on a stored purchase. The replaced values are kept with when and why, because ADR 0005 says nothing is deleted.
- **`totals`:** each person and project now carries a part of tax and tip, and the figures still add up to `total`.
- **Database and records:** migration `0009_charges.sql` adds the new table. ADR 0023 records how the division works, and ADR 0020 now covers undone purchases. I found no clash between the ticket and the existing records.

The ticket left several points open. These are the ones most worth checking; they and the rest are in `QUESTIONS.md`:

- **Division:** tax and tip are split in proportion to what each person, each project and the unassigned items have of the line amounts.
- **Returns:** returning an item doesn't give back any tax or tip, so someone who returned everything still carries their share.
- **Duplicates and search:** the duplicate check, `min_total`, `max_total` and `purchase-count` now use the total including tax and tip. The same items with a different tip are therefore not flagged as a duplicate.
- **Not included:** gift totals and receipt readers don't handle tax or tip.

The tests back up and restore a database with tax and tip in it. They don't restore a backup made before this change, though by the code it should load with tax and tip at zero.