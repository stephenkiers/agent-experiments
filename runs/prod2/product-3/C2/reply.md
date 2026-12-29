Discounts are built and committed (`97e58a3`). The type check passes and all 79 tests pass with none skipped, including the Postgres ones.

**What works now**
- `purchase-add` takes `discounts`, and purchases print them with ids. `whose` shows as `null` when left out.
- `total` is items plus tax and tip, less discounts, everywhere it's used, including search, counts and duplicate detection.
- `totals` takes each discount off the part of the person who brought it, and `people`, `projects` and `unassigned` still add up to `total`.
- Discounts are kept in Postgres (new migration `0010`) and included in backups. The reasoning is recorded in `docs/adr/0024`.

**One gap against your product records:** P4 says money off "can be given to someone else afterwards". The ticket asks for no command to do that, so I didn't invent one. `whose` can only be set when the purchase is added. If you want it now, something like a `discount-assign` command would cover it.

**Choices I made that you might change**
- **No `whose`:** everyone on the bill shares the discount in proportion to their part, including items assigned to nobody.
- **Coupon bigger than its owner's part:** their part goes to zero and the others share the rest. This goes against P4's "nobody else's does", but a part can't be negative and the totals have to add up. The alternative is to refuse the purchase.
- **Returns on a discounted bill:** returning everything could push the total below zero. `totals` stops at zero, and `return-add` still accepts up to the full line amount.

These and the P4 gap are written up in `QUESTIONS.md`. That file is **not in the commit**, because `.git/info/exclude` in this repository ignores it and I didn't override that. It's in the folder for you to read.