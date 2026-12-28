I merged t2, t3 and t4 into `main` and committed. All 32 tests pass and the type check is clean.

**Conflicts that needed more than keeping both sides:**
- **`line-split` and removed duplicates:** it now uses the same purchase lock as the other line changes, so splitting a line on a removed duplicate returns `not_found`.
- **Returns on split lines:** repeated rounding could push someone's total below zero. Three returns of 0.01 on a 0.03 line split three ways left the first person at -0.02. A share can now give back only what it has left, and any excess comes off the next share.
- **Tests:** the t2 and t3 tests used the same currencies and would have skewed each other's totals, so I changed the currencies in the t2 tests. I also added two tests for splits, returns, duplicates and search used together.

**Decisions for you to check** (both are in `QUESTIONS.md`):
- `purchase-count` and the `min_total` / `max_total` filters use the purchase total before returns. Only `totals` subtracts returns.
- The cap on returns changes how t3's split rule behaves, but only where the old rule would have taken more than a share had left. I didn't have the t3 ticket, so check this against its wording.

`QUESTIONS.md` is in the folder but not in the commit, because `.git/info/exclude` ignores it.