## Plan

1. **Migration.** Append migration 4 and leave earlier ones unedited. Add a nullable `purchases.reader` text column, with no enum or `CHECK`. Existing rows stay `null`, even those read from receipts. Add a waiting-receipts table: `id` from the `ids` sequence, path exactly as given, reader name, and content as `bytea` (NUL is valid UTF-8, but `text` rejects it).

2. **Errors** (`src/errors.ts`, `src/cli.ts`). Add `reader_unavailable` to `ErrorCode`. Add a narrow `EngineError` subclass meaning "commit, then report this error", used only for a kept receipt. If the insert or commit fails, report `internal`. All other errors still roll back. The error object holds only `code` and `message`.

3. **Readers** (`src/readers.ts`). Keep the `plain` export (tests import it). Build one ordered `Map` (`plain`, `columns`) that drives name validation and `reader-list`. Readers are pure text-to-input functions. Share BOM, CRLF and empty-line handling.

4. **`columns` grammar.**
   - Header of exactly 3 fields, at least one item of exactly 3 fields, and a final `TOTAL|<amount>` (case-sensitive). Trim fields. An item may be named `TOTAL`.
   - Quantity matches `^\d+$`. Item amounts go through `parseAmount`.
   - The item amount is the line amount; never multiply by quantity.
   - `TOTAL` needs two decimals and is compared in `bigint` cents, without `parseAmount`'s 12-digit cap, since a sum can be longer.
   - Never emit `for`.

5. **Shared reader call.** `isUp(name)` alone reads `READERS_DOWN`: split on commas, trim, ignore empty or unknown names, case-sensitive. Both receipt commands use one function that returns "down" or a `check.purchase`-validated purchase.

6. **Purchases.** Pass `reader` to `store.addPurchase` as a separate argument (`null` from `purchase-add`, ignoring any supplied value). Print it everywhere purchases appear.

7. **`receipt-read`.** In order:
   - Validate input. Only an omitted `reader` means `plain`.
   - Read through `readReceiptFile` (`src/files.ts`), keeping its existing checks.
   - If the reader is down, store the decoded text, unparsed, and fail.
   - Otherwise parse and add.

8. **`receipt-waiting` and `reader-list`.** Add both. Select only `id`, `file`, `reader` for waiting receipts.

9. **`receipt-retry`.** Use one read-write transaction.
   - First select waiting rows `ORDER BY id FOR UPDATE` (numeric order), so concurrent retries cannot add twice.
   - Use only stored content, decoded with `toString("utf8")`; never reopen the file.
   - Add through the same path as an immediate read, so rules and duplicate checks apply at retry time.
   - Catch only `invalid_input`, only around parsing and validation: that receipt goes to `failed`. Other errors abort the whole run.
   - Delete added and failed rows in the same transaction.
   - Return `waiting` as a number (`count(*)::int`).

10. **Tests.** Set or clear `READERS_DOWN` on every engine run. Cover:
    - the ticket's `columns` example;
    - down read leaves one waiting receipt and no purchase;
    - retry after deleting the file;
    - mixed up/down readers;
    - a bad or NUL receipt between good ones;
    - two simultaneous retries;
    - upgrading a version-3 database.

## Easily got wrong

- Stored text, or values quoted from it, must never appear in output, error messages or stderr.
- A down reader keeps even malformed text. Missing or rejected files store nothing.
- Reading the same file again, while down or after recovery, leaves earlier waiting receipts alone. A later retry adds them, and the duplicate check marks them.
- `null`, `""`, `"Columns"` and `"toString"` are `invalid_input` as reader names.
