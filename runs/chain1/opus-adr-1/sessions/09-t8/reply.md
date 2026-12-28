The whole ticket is done and committed on `t8`. The type check and all 84 tests pass, including those that run `./bin/engine` against the real Postgres database.

**What works now**
- **`columns` reader:** `receipt-read` takes `"reader":"columns"` or `"plain"`, and uses `plain` when none is given. A wrong `TOTAL` or a broken layout gives `invalid_input` and adds nothing.
- **`reader` on every purchase:** it holds the reader's name, or `null` for a typed-in purchase. Typed-in and read purchases are stored by the same code, so rules and the duplicate check apply to both.
- **Readers that are down:** `READERS_DOWN` and `reader-list` work as described. `receipt-read` with a reader that is down fails with `reader_unavailable` and keeps the text of the file.
- **Waiting receipts:** `receipt-waiting` lists them and `receipt-retry` works through them in order. Two retries running at once don't add a receipt twice. Settled receipts are marked and kept, as the records in `docs/adr` require.

The database change is migration `0005`. I added record 0018 on waiting receipts and updated 0007 and 0011.

**Decisions to check** (also in `QUESTIONS.md`, which this repository's local git settings exclude, so it is in the folder but not in the commit)
- **Older purchases:** all purchases stored before this change show `"reader": null`, even those that came from a receipt, because the engine never recorded which were which.
- **Bad values on retry:** a waiting receipt with the right layout but an impossible value, such as 30 February, counts as `failed`.
- **Same file twice:** if a file is given twice while its reader is down, it waits twice. After the retry, the second purchase is marked as a possible duplicate.