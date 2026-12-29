Tax and tip now work as the ticket describes, and the work is committed. The type check is clean and all 75 tests pass, including those against Postgres.

- **Purchases:** `purchase-add` accepts `tax` and `tip`, and every purchase prints `items`, `tax`, `tip` and `total`.
- **`charge-set`:** it changes either or both, and keeps the replaced values because ADR 0005 says nothing is deleted. It needs a new migration, `0009`, and backups include the new table.
- **`totals`:** each purchase's tax and tip are divided in proportion to each person's and project's items. I added ADR 0023 to record this.

**`QUESTIONS.md` is not in the commit.** It's in this folder, but `.git/info/exclude` keeps it out of git and I didn't override that.

**Please check these first:**
1. **The product record's example is wrong by its own rule.** With 30.00 and 10.00 of items and 12.00 of tax and tip, proportional shares are 9.00 and 3.00, but `docs/product/0001` says 6.00 each. I followed the rule, not the example.
2. **Removed duplicates:** `docs/product/0002` says they can always be fetched by id, but ADR 0016 and the current code return `not_found`. The ticket doesn't cover this, so I left it as it is.
3. **Hand-set shares:** `docs/product/0001` says a person can set someone's share of tax and tip by hand. The ticket gives no command for that, so I didn't build one.

**Choices I made where nothing said**, which you might want to change:
- Items assigned to nobody carry no tax or tip, unless no one on the purchase has any item amount.
- Returns don't reduce tax or tip or change who carries them.
- Search limits, purchase counts and duplicate detection use the new `total`.
- Gift amounts exclude tax and tip.
- `charge-set` returns `conflict` on an undone purchase, and `invalid_input` if you give neither `tax` nor `tip`.