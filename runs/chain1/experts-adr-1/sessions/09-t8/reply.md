Both parts of T8 are built and committed (`ecc65bc`). The type check is clean and all 76 tests pass, on both the in-memory store and Postgres.

- **Second reader:** `receipt-read` now accepts `"reader":"columns"`, and every purchase shows its `reader` (`null` if typed in).
- **Reader down:** with a reader listed in `READERS_DOWN`, `receipt-read` fails with `reader_unavailable` and keeps the file's text. `receipt-waiting`, `receipt-retry` and `reader-list` work as the ticket describes.
- **Database:** migration `005_readers.sql` adds the new column and the table of waiting receipts.
- **Docs:** I updated the README and added decision record `docs/adr/0016`.

Choices worth checking, also in `QUESTIONS.md`:

- **Bad values:** a waiting receipt that parses but has an impossible date or too many lines is listed in `failed` on retry and stops waiting.
- **Repeat reads:** reading the same file again while its reader is down queues a second copy. Once both are added, the second is flagged as a duplicate.
- **Kept text:** the text of parked receipts stays in the database even after they are added or fail. The reason for a failure is stored, but no command shows it.

As a last check I ran `migrate` and `reader-list` against this folder's database, so it now holds the engine's empty tables.