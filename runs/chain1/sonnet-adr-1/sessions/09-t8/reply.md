The work is committed (`0dfca67`), and I'm writing up the summary now.

The ticket is done and committed on `t8` as `0dfca67`. The type check passes, and all 43 tests pass with none skipped, including the ones that run `bin/engine` against Postgres.

**What's in place**
- **Second reader:** `receipt-read` accepts `"reader":"columns"`, and every purchase now shows `"reader"`.
- **Reader down:** with the reader listed in `READERS_DOWN`, `receipt-read` fails with `reader_unavailable` and keeps the file's text.
- **New commands:** `reader-list`, `receipt-waiting` and `receipt-retry`. Two retries run at once don't add a receipt twice.
- **Records:** there is a new migration (`0005_readers.sql`), a new decision record (ADR 0019) and a small update to ADR 0011.

**Decision to check:** purchases stored before this change show `"reader": null`, even ones that came from `receipt-read`, because nothing recorded how they arrived. This and three smaller choices are in `QUESTIONS.md`.

The test run also tried to reach `registry.npmjs.org` and was blocked, probably npm's update check. The tests passed without it.