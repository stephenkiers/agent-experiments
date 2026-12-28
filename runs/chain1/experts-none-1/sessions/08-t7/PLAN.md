# T7 plan

1. **Migration (new, appended; `migrate.ts`).** On purchases, returns and rules, add nullable `undo_seq` (from a new dedicated sequence) and `undo_why`. Non-null `undo_seq` means undone. Keep this separate from `removed`.

2. **Live views and reads (`store.ts`).** Define `live_purchases` (not removed or undone), `live_returns` (not undone, on a live purchase) and `live_rules`. Use them for all listing, counting and matching, including `returned` sums, both sides of `totals`, `findOriginal`, `listDuplicates`, `rule-apply`, `rule-suggest` and rule loading.
   - `purchase-get` and `purchase-list include_undone` (strict boolean) read undone purchases explicitly, with their lines, totals and live returns.
   - A duplicate case is hidden, and resolving it is `conflict`, while either side is undone. Leave `duplicate_of` stored and printed.

3. **Guard writes.** `line-assign`, `line-split`, `return-add` and `duplicate-resolve` on an undone purchase give `conflict`. Check under the row lock, before person or project lookups. Removed remains `not_found`.

4. **`undo`, `redo`, `undo-list`.** Drive all three from one kind-to-table registry.
   - Exactly one kind key, a string; otherwise `invalid_input`. `why` follows the existing non-blank text rule (`null` is invalid). `redo` ignores it.
   - Removed purchases and their returns are `not_found`, and never listed.
   - Returns may be undone or redone while their purchase is undone. Purchase undo doesn't touch them.
   - Redoing a return is `conflict` if live returns plus it would exceed the line.
   - Lock order: `engine:purchases` advisory lock, purchase row, then one undo-order advisory lock. Check state after locking.
   - `redo` clears `undo_seq` and `why`. Order `undo-list` by `undo_seq`.

5. **`backup` (new `backup.ts`).** Keep fixed lists of tables (parents first), columns and sequences.
   - In one `REPEATABLE READ READ ONLY` transaction, dump every row, with each value as text or null (dates via `to_char`). Include sequence `last_value` and `is_called`.
   - Write JSON with a format marker, format version, schema version and checksum.
   - Write to a random temporary file beside the target (`wx`, `0600`), fsync, rename, and remove it on failure.

6. **`restore`.**
   - First read and validate marker, versions, checksum and exact shape. Accept only the current versions; note in `migrate.ts` that later migrations must handle old backups deliberately.
   - Then, in one transaction, lock all data tables `IN EXCLUSIVE MODE` and require them empty (`conflict`).
   - Insert with `jsonb_to_recordset` in parent-first order, originals before duplicates.
   - Check rules the schema doesn't enforce, such as returns within their line.
   - Set sequences with `ALTER SEQUENCE … RESTART WITH`, preserving unused state.
   - Any data error is `invalid_input`.

7. **Tests.**
   - Compare catalog tables, columns and sequences in `current_schema()` with the backup lists.
   - Round-trip into a differently named schema, compare all read outputs, then add new items and check ids and order.
   - Restore more than 65,535 values.
   - Cover damaged files, non-empty targets and each `conflict` above.

## Easily got wrong

- Exclude undone returns *before* `returnTotals` splits amounts. `redo` reuses the original row and id.
- An undone rule stops future assignments only. Existing shares and reasons stay, and `redo` restores its original priority.
- Paths: `""` or NUL is `invalid_input`. Don't normalise paths.
- A missing file or parent folder is `not_found`. Directories, FIFOs, devices and unwritable targets are `invalid_input`. `stat` before opening.
- The receipt's 1 MiB limit must not apply.
- Restore errors must never quote file contents or Postgres details.
- Never use `setval`; it doesn't roll back.
- Keep SQL schema-unqualified.
