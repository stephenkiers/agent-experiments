Tax and tip now work as the ticket describes, and the work is committed. The type check passes and all 72 tests pass, including the Postgres ones.

- **Purchases:** `purchase-add` accepts optional `tax` and `tip`. Every purchase prints `items`, `tax`, `tip` and `total`.
- **`charge-set`:** it sets either or both, and keeps the values it replaces.
- **`totals`:** tax and tip are shared in proportion to what each person or project has on the purchase, and the figures still add up to `total`.
- **Storage:** a new migration, `0009`, adds the table, and backups include it. ADR 0023 records the decision, and ADR 0020 now covers undone purchases.

**`QUESTIONS.md` is not in the commit.** `.git/info/exclude` lists it, so I left it in the folder, untracked. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.

These choices in it are the ones most worth checking:

- **Returns:** returning an item gives back its line amount only. Its tax and tip stay in `totals`, even if the whole line is returned.
- **Other totals:** `purchase-count`, `min_total`, `max_total` and duplicate detection now use the total with tax and tip. So a purchase entered with tax won't be flagged as a copy of the same one entered without it.
- **ADR 0015:** it says a purchase's total is never rewritten. I read that as being about returns, so it doesn't block `charge-set`. No total is stored, but please confirm that reading.
- **Gifts and receipts:** gift totals leave out tax and tip. The two receipt layouts don't read them, so add them afterwards with `charge-set`.