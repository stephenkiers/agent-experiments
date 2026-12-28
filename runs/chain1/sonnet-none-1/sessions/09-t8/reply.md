The ticket is done and committed as `595bc74` on `t8`. The type check passes and all 25 tests pass, including new ones for the `columns` layout and the down-reader cases.

- **Second reader:** `receipt-read` now takes `"reader":"columns"` or `"plain"`, and every purchase shows which `reader` it came through (`null` if typed in).
- **Reader down:** the command fails with `reader_unavailable` and keeps the receipt's text. `receipt-waiting`, `receipt-retry` and `reader-list` work as the ticket describes.
- **Database:** run `./bin/engine migrate` on an existing database to add the new column and table.

**`QUESTIONS.md` is not in the commit.** This repository's `.git/info/exclude` lists it, so it is only on disk. If you want it committed, run `git add -f QUESTIONS.md`.

The decisions recorded there that you might want to change:
- Receipts read before this change show `reader: null`, because which reader they came through was never stored.
- A file that isn't readable text fails as usual, even if its reader is down, and nothing is kept waiting.
- On retry, a receipt with an invalid value, such as an impossible date, counts as `failed`, the same as a broken layout.