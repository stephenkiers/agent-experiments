Tax and tip are in and committed, as the ticket describes. All 74 tests pass, including the Postgres ones, and the type check is clean.

- **Commands:** `purchase-add` accepts `tax` and `tip`, and purchases print `items`, `tax`, `tip` and `total`. The new `charge-set` changes either or both.
- **Totals:** each person's and project's total now includes their share of tax and tip.
- **Storage:** a new migration (`0009_charges.sql`) adds a table for them. Replaced values are kept, as your "nothing is deleted" record requires, and they survive backup and restore.
- **Records:** I added ADR 0023 for how tax and tip are divided, and updated ADR 0020 so `charge-set` on an undone purchase is a `conflict`. Nothing in the ticket clashed with an existing record.

The ticket left some things open, so check these decisions (all are in `QUESTIONS.md`):

- **Sharing:** tax and tip are split in proportion to what each person or project has of the items. Unassigned items take their share too.
- **Returns:** returning an item doesn't reduce tax or tip. If the shop refunded some, correct it with `charge-set`.
- **Totals elsewhere:** search limits, counts and duplicate detection use the new total. Two purchases that differ only in tip are no longer flagged as duplicates.
- **Gifts:** a gift's amount still excludes tax and tip.
- **Receipts:** neither receipt layout can carry tax or tip, so a purchase read from a receipt has none until you set it.

During the test runs the sandbox blocked a connection to `registry.npmjs.org`, probably npm checking for updates. The tests didn't need it.