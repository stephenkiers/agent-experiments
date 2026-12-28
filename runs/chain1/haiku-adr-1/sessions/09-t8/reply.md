T8 is done and committed as `7b81e76` on branch `t8`. All 83 tests pass, typecheck is clean, and I ran the new commands through `./bin/engine` against the real database.

**What's in it**
- **`columns` reader** (`src/readers/columns.ts`): reads the merchant line, the item lines and the `TOTAL` line. It refuses a layout that doesn't fit, and a `TOTAL` that isn't the sum of the items, with `invalid_input`.
- **`receipt-read`** takes `"reader"`: `plain` when it's left out, and any unknown name is `invalid_input`. Every purchase now carries `"reader"`, which is `null` for typed-in purchases.
- **Readers down**: `READERS_DOWN` names the readers that are down. A receipt read with a down reader fails with `reader_unavailable`, adds nothing, and its text is kept as a waiting receipt.
- **New commands**: `reader-list`, `receipt-waiting` and `receipt-retry`, with the output shapes the ticket gives.
- **Schema**: migration `0005` adds `purchases.reader` and a `receipts_waiting` table. Postgres and in-memory stores both implement the new methods.
- **Records**: ADR 0012 is overwritten to cover two readers, and ADR 0019 is new and covers waiting receipts.

**Choices I made that you may want to change** (also in `QUESTIONS.md`)
- A purchase added through `receipt-retry` and its receipt are settled in one transaction, so a crash can't leave them half-done.
- Each failed `receipt-read` while a reader is down makes a new waiting receipt, even for the same file.
- `reader: null` in `receipt-read` is `invalid_input`, not the default.
- I added `reader_unavailable` as the one new error code, which the contract allows.

**Things to know**
- Purchases added by `receipt-read` before this change have `reader: null`, because nothing stored tells them apart from typed-in purchases. I did not backfill them.
- `QUESTIONS.md` is in this repo's `.git/info/exclude`, so git does not track it. It's in the folder, but it is not in the commit.
- The smoke test left its purchases in the folder's database, since that's the only database I have.
- `npm test` prints a sandbox message about a blocked connection to `registry.npmjs.org`. The tests still pass, and I didn't need network access.