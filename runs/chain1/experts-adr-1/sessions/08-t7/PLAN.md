## Steps

1. **Migration:** add an `undos` table (kind, thing id, `why`, identity `seq`, undone time, redone time). Never delete rows; "undone" means a row with no redone time. Take times from the injected clock, including removal times. Give `migrations/003`'s `listForMatching` its own query using only 003-era schema, not the shared `FROM`.

2. **Storage (Postgres and memory):** filter undone purchases, returns and rules in shared reads, including `returned` sums, `listReturns`, matching, `rule-apply` and `rule-suggest`. Make the line lock report "undone" separately from "missing/removed", with an explicit include-undone read for re-placing returns.

3. **`undo`/`redo`/`undo-list`:**
   - Require exactly one string id key; check `why` with `asText`.
   - Lock the thing, then check state in a later statement. For purchases, take `lockMatching()` before the row lock.
   - Purchases removed as duplicates, and their returns, are `not_found`.
   - Returns can be undone or redone while their purchase is undone.
   - Either way, retire the line's parts and re-place live returns in order added. `redo` is `conflict` if it no longer fits.
   - Undoing a purchase leaves its returns' own state alone.

4. **Other commands:** `line-assign`, `line-split`, `return-add` and `duplicate-resolve` on an undone purchase are `conflict`. `rule-apply` and `purchase-add` lock rules `FOR SHARE` and recheck they are live.

5. **Duplicates:** while either side is undone, hide the case and print `duplicate_of: null`, without rewriting it. When `duplicate-resolve` removes B, repoint open cases against B to B's original, keeping the old target on record.

6. **Dump/load:** add these to the storage interface, implemented by both stores. In Postgres:
   - Discover tables and columns from the catalog for `current_schema()`, excluding `schema_migrations`.
   - Dump in one `REPEATABLE READ` transaction, using `to_jsonb(row)::text`.

7. **Backup file:** header (marker, version, migration names), one row per line, trailer (row count, SHA-256). Stream it, with a documented 1 GiB limit enforced by both commands.
   - Write a random temp file beside the target (exclusive, `0600`), fsync, rename; remove it on failure.
   - Missing parent: `not_found`. Unwritable, NUL, or non-regular target (including a symlink to one): `invalid_input`.
   - Print the path as given.

8. **Restore:** open non-blocking and require a regular file. In one transaction:
   - Lock all tables; any row is `conflict`.
   - Require identical migrations and catalog names; use only catalog identifiers in SQL, with values as parameters.
   - Insert in foreign-key order with `jsonb_populate_record` and `OVERRIDING SYSTEM VALUE`.
   - Before commit, check normal input bounds, shares summing to line amounts, and consistent return parts.
   - Restart identities with `ALTER TABLE … RESTART WITH`, not `setval`.
   - Any bad data is `invalid_input` with a fixed message.

9. **Docs:**
   - Decision records: 0011 (restore bypasses the share writer), 0013 (undo/redo re-places returns), 0014 (undone matches, hidden cases, repointing).
   - README: the limit; backups are unencrypted and include undone and removed data; restore only trusted files.

10. **Tests:**
    - Undo cases in `behaves` (`test/store.test.ts`).
    - `migrate` on empty and 004-with-data databases.
    - Table-by-table backup round trip, then add and undo to check ordering.
    - Failed restore leaves the database empty; failed backup preserves the old file.

## Easily got wrong

- Re-placing returns through a lock that hides undone purchases erases the line's split.
- Only `purchase-get`, `purchase-list` with `include_undone` (a boolean) and `undo-list` reveal undone things. Search and count ignore the flag.
- Every printed purchase needs `undone`.
- Undone rules keep existing assignments and regain their old priority on `redo`.
- Never pass bigints or timestamps through JS numbers or `Date`.
- Restore checks for a missing file before emptiness.
