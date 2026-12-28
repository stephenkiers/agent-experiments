# Plan: T8, second reader and down readers

1. **Decision record.** Add an ADR (required by 0010) for parking receipts and retrying them.

2. **Migration `005`** (leave 001–004 alone):
   - Add nullable `purchases.reader` text, with no backfill, enum or `CHECK`.
   - Add a waiting-receipts table: `id`, identity `seq`, path as given, reader name, content `bytea`, received time, resolved time, outcome, failure message, purchase id.

3. **Readers (`src/readers/`).** Add a pure `columns` parser. Keep one ordered registry (`plain`, `columns`) that drives name checks, `reader-list` and retry. The core sees only a port with async `up()` and `read(text)`; `read` throws `reader_unavailable` when down. A wrapper outside the core reads `READERS_DOWN` each run (trim; ignore empty and unknown names; case-sensitive). Add the code to `src/core/errors.ts`.

4. **`columns` rules.**
   - Exactly three fields in the header and each item line, at least one item, digits-only quantity, and a final `TOTAL|<amount>`.
   - Trim values; handle BOM, CRLF and blank lines as `plain` does.
   - Amounts are line totals. Compare in `BigInt` cents using `parseAmount`.
   - Cap `TOTAL` at 1000 × the single-line maximum (the largest legal sum), and list that limit in the README.

5. **Purchases.** Split `addPurchase` into a pure check and a write taking an open `Tx`. Pass `reader` as a separate internal argument. Wrap the `purchase-add` registration so `pool` cannot land in it. Return `reader` from every purchase output, in both stores.

6. **Storage.** Put waiting-receipt operations on `Store`/`Tx`, implemented in `memory.ts` and a new `postgres-receipts.ts`. Put park/list/retry logic in core.

7. **`receipt-read`,** in this order:
   - Check the reader name (absent means `plain`).
   - Reject a path failing `isStorable` as `invalid_input`.
   - Read through `readTextFile` (`src/cli/file.ts`).
   - Call the reader, outside any transaction.
   - If down, commit the waiting row, **then** throw.

8. **`receipt-retry`.**
   - List waiting ids and reader names, then fetch, read and check one text at a time, outside transactions. Keep only drafts and outcomes.
   - In one `write`, lock those rows `ORDER BY seq FOR UPDATE` (before `lockMatching`), skip resolved ones, then add purchases and mark outcomes.
   - Count `waiting` at the end of that transaction.

9. **`receipt-waiting` and `reader-list`.** Register both. `receipt-waiting` never selects content.

10. **Tests.** Make `engine()` in `test/helpers.ts` drop any inherited `READERS_DOWN` and let tests set it. Through `bin/engine` on Postgres, cover: parking; retry after deleting the file; NUL content; concurrent retries; a mid-retry database failure; upgrading a populated 004 database.

11. **README.** Document the new commands, field, layout and variable. Say that parked file contents stay in the database, older purchases show `null`, and repeating a failed read queues another copy.

## Easily got wrong

- **Never delete resolved rows** (ADR 0005). Keep the content, and record when and why.
- Only `invalid_input` marks a receipt `failed`, with its message (fixed strings, never quoting the file). `reader_unavailable` or an unregistered stored name leaves it waiting. Any other error aborts the whole retry.
- A down reader parses nothing, and no other reader is tried.
- Retry never reopens the path. Rules and duplicate checks apply at retry time, in waiting order.
- Content is `bytea` because `text` rejects NUL.
- `migrate` runs duplicate logic before `005`: keep `reader` out of `listForMatching` and any shared SQL it uses.
- Do not cap the number of waiting receipts.
