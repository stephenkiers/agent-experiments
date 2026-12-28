## Steps

1. **Migration 2** (append it, leaving migration 1 alone):
   - Add `returns`: id from `ids`, indexed `line_id` FK, bigint cents > 0, date.
   - Add to `purchases` a nullable `duplicate_of` reference and `removed boolean not null default false`.
2. **Backfill in that migration.** Flag existing duplicates as open cases, in id order. This needs a code step in `migrate.ts`. Keep it frozen: its own SQL using only version-2 columns, sharing only the pure merchant normaliser.
3. **Matching.** Same date, currency and gross line total (returns ignored). Compare merchants after stripping U+0020 only from the ends, then JS `toLowerCase()`. Don't use `trim()` or Postgres `lower()`. Stored text stays unchanged.
4. **`addPurchase`** (shared by `purchase-add` and `receipt-read`): take a transaction advisory lock before assigning ids, then set `duplicate_of` once, to the lowest-id non-removed match.
5. **Removed purchases.** `keep:false` is a soft delete, even if the purchase has returns or assignments. Exclude it from `purchase-list`, `totals`, matching and `duplicate-list`. `purchase-get` on it, and `line-assign` or `return-add` on its lines, give `not_found`.
6. **Locking.** `return-add`, `line-assign` and `duplicate-resolve` lock the purchase row `FOR UPDATE` first (then the line, if needed), and check state after the lock.
7. **`return-add`.** Validate input before touching the database. After locking, sum existing returns in a separate statement, then insert. Print the stored row (amount via `formatAmount`, date via `to_char`).
8. **`duplicate-resolve`.** `keep` must be a real boolean, otherwise `invalid_input`. Any known purchase that isn't an open case, including a removed one, is `conflict`.
9. **`duplicate-list`.** Order by purchase id, not date.
10. **Loaders.** Add `returned` in `loadLines`, and `returned` and `duplicate_of` in `loadPurchases`, so every command printing a line or purchase gets them. Load returns in a separate query and combine in code.
11. **Split function** (pure, `BigInt` cents). For one return and the line's current ordered shares: each gets `floor(return × share / sum of shares)`, then leftover cents go one each from the first. No shares means `unassigned`.
12. **`totals`.** Apply the split to each return separately, in id order, at read time. Derive `total`, people, projects and `unassigned` from the same net figures.
13. **Tests:**
    - Migrate a populated pre-ticket database, then migrate again after resolving cases; nothing should change.
    - Run parallel `return-add` on one line, parallel identical `purchase-add`, and opposing `duplicate-resolve` calls.
    - Unit-test the split.

## Easily got wrong

- Joining `returns` into line or share queries repeats rows and inflates sums.
- Splitting a line's summed returns gives different cents from splitting each return.
- Apportioning at `return-add` goes stale after `line-assign`. Past returns must follow the current shares.
- Purchase `total`, line `amount` and `shares` stay gross.
- Lines have at most one share today. Whoever adds multi-share splitting must stop repeated leftover cents from overdrawing a share (`formatAmount` can't print negatives). Don't add a skip rule now.
