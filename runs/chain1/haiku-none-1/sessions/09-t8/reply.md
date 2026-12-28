T8 is done and committed on `t8` as `44e874c`. All 64 tests pass (51 existing, 13 new), and `tsc --noEmit` is clean.

**What I built**
- **`columns` reader** in `src/receipt.ts`. It checks the layout, the quantity and amount formats, and that `TOTAL` equals the sum of the item amounts. Anything else is `invalid_input`.
- **`receipt-read`** takes `"reader"`: `plain` by default, or `columns`. Any other name is `invalid_input`. Every purchase now has a `reader` field, `null` when typed in.
- **`READERS_DOWN`**: `receipt-read` on a down reader fails with `reader_unavailable`, adds nothing, and stores the receipt's text as waiting. This is the one failure that keeps data. It needed a flag on `EngineError` so `withTx` commits before reporting the error.
- **New commands**: `reader-list`, `receipt-waiting`, and `receipt-retry`. Retry handles each receipt in its own savepoint, so a receipt that can't be read leaves nothing behind.
- **Tests** in `test/readers.test.ts`, and a schema change in `src/db.ts` (a `reader` column on purchases, and a `receipts_waiting` table). I also smoke-tested the commands by hand against the database.

**Things to know**
- **`QUESTIONS.md` is not committed.** The repo's local `.git/info/exclude` ignores it. I didn't change that exclude. The file is in the folder, so you can commit it if you want it in history.
- **Old purchases** added before T8 through `receipt-read` show `reader: null`. The database doesn't record which reader they came from, so I didn't guess.
- **Decisions I made where the ticket was open** are listed in `QUESTIONS.md`. The main ones: an explicit `"reader": null` is `invalid_input`, and any `invalid_input` from a waiting receipt counts as `failed`, not only layout errors.
- **Sandbox:** `npx` tried to reach the npm registry, which is blocked. I called the local `node_modules/.bin/tsc` instead.