T8 is finished and committed on `t8`. The type check is clean, and the full run passed all 40 tests. After that run I made a type-only fix in the new test file, then re-ran the type check and that file's 4 tests, which passed.

- **Second reader:** `receipt-read` now accepts `"reader":"columns"`, and every purchase shows its `reader` (`null` if it was typed in).
- **Reader down:** `receipt-read` fails with `reader_unavailable` and keeps the file's text to be read later.
- **New commands:** `reader-list`, `receipt-waiting` and `receipt-retry` work as the ticket describes.
- **Database:** a new migration adds the `reader` column and the table of waiting receipts; earlier migrations are unchanged.
- **Tests:** the new ones are in `test/receipts.test.ts`. They include two retries at once and upgrading an older database.

`QUESTIONS.md` has the decisions I made where the ticket left things open. It is **not in the commit**, because `.git/info/exclude` lists it (along with `PLAN.md` and `TICKET.md`), and I left that as it is.

The decision you're most likely to want to change: if a reader is down and the file itself is unusable (not UTF-8, over 1 MB or not a regular file), the command returns `invalid_input` and nothing is kept.