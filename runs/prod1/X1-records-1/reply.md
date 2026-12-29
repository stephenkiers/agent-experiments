Tax and tip work as the ticket describes, and the work is committed. The type check is clean and all 71 tests pass, including the Postgres ones.

- **Purchases:** `purchase-add` takes optional `tax` and `tip`. Every purchase now prints `items`, `tax`, `tip` and a `total` of all three.
- **`charge-set`:** it sets either or both on a stored purchase. The values it replaces are kept, because ADR 0005 says nothing is deleted.
- **Totals:** tax and tip are split equally between the people and projects with a share in the purchase.
- **Storage:** a new migration, `0009_charges.sql`, adds a table for them, and backups include it.
- **Records:** I added ADR 0023 and one sentence to ADR 0020. Nothing in the ticket clashed with an existing record.

The choices you're most likely to want to change are these; all the open points are in `QUESTIONS.md`:

- **Rounding:** tax and tip are added together and then divided once, so no one pays more than one cent (or the currency's smallest unit) above anyone else on a purchase.
- **Unassigned lines:** they don't take any of the tax or tip. If anyone has a share, those people and projects pay all of it.
- **Returns:** returning items doesn't reduce tax or tip, even if every line is returned. Use `charge-set` to change them.
- **Duplicates:** they're compared on the new total, so the same bill entered once with a tip and once without isn't flagged.
- **Undone purchases:** `charge-set` on one returns `conflict`.