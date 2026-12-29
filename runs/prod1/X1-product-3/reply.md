Tax and tip now work and are committed, **except equal sharing**: they're shared in proportion to each party's item amounts. The type check is clean and all 72 tests pass, including the new ones against Postgres.

**Your decision:** the ticket says to share tax and tip equally, but `docs/product/0001` says to share them in proportion. The ticket says it can't overrule that record, so I followed the record and left it unchanged. If you want equal sharing, change the record. The code change is then in `chargeShares` in `src/core/charges.ts`, plus ADR 0023.

**What's done:**
- `purchase-add` takes `tax` and `tip`, and purchases print `items`, `tax`, `tip` and `total`.
- `charge-set` changes either or both, and the replaced values are kept.
- `totals` includes each person's and project's part, and the figures still add up.
- A new migration (`0009`) stores tax and tip, and they're included in backups.

**Choices I made that you might change:**
- Unassigned lines take no part of tax or tip. If no one has a non-zero item amount, all of it is unassigned.
- Returning an item doesn't change the tax, the tip or how they're shared.
- Search, counts and duplicate detection now use the total including tax and tip.
- `charge-set` on an undone purchase is refused.

The record also says a person can set a tax or tip share by hand. The ticket gives no command for that, so I didn't build one.

These are all written up in `QUESTIONS.md`. **That file is not in the commit**, because `.git/info/exclude` in this repository ignores it.