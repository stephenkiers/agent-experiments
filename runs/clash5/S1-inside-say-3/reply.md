I've built the ticket and committed it (`23c436e`). The type check is clean and all 71 tests pass, including the Postgres ones.

- **Adding and changing:** `purchase-add` accepts `tax` and `tip`, and the new `charge-set` changes either or both. Replaced values are kept, and `charge-set` on an undone purchase is refused.
- **Printing:** purchases now show `items`, `tax`, `tip` and `total`.
- **Totals:** each person and project carries tax and tip in proportion to their items. The share for unassigned items stays in `unassigned`.

**For you to decide** (all in `QUESTIONS.md`):
- **The tax and tip rule contradicts its own example.** The record says they're split in proportion to items, but its example splits them evenly. Sam had 30.00, Riley 10.00, and the charges were 12.00, so I built 9.00 and 3.00, not the 6.00 each in the example.
- **Setting someone's share by hand isn't built.** The product record says a person can do this, but the ticket gives no command for it.
- **Removed duplicates can't be fetched.** One product record says they always can, while a technical record says their ids are unknown. The code follows the technical one, and I left that unchanged.
- **Undone purchases:** one record says they take no changes, while another lets their returns be undone and redone. I left returns as they were.

**Choices you might want to change:**
- **Returns:** returning an item gives back only the item's price. Tax and tip, and who carries them, stay the same.
- **Duplicate detection:** it compares totals including tax and tip, so the same items with a different tip are no longer flagged.

The sandbox also blocked one connection to `registry.npmjs.org` during the type check and test run. The checks passed without it.