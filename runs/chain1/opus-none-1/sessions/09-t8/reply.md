The whole ticket is done and committed on branch `t8`. All 58 tests and the type check pass, and I also ran the down-and-retry flow through `./bin/engine`.

**What's new**
- **`columns` reader:** `receipt-read` takes an optional `reader`. Leaving it out still means `plain`, and any other name is `invalid_input`.
- **`reader` on purchases:** every purchase now shows the reader it came through, or `null` if it was typed in.
- **Readers that are down:** `receipt-read` fails with `reader_unavailable` and keeps the file's contents in the database.
- **New commands:** `receipt-waiting`, `receipt-retry` and `reader-list`.
- **Retries:** one bad receipt doesn't undo the others in the same run. Two retries at the same moment don't add a receipt twice.

**What I decided where the ticket was open**
- **Older purchases show `reader: null`**, even those read from a receipt, because the database never recorded where they came from. Run `migrate` on existing databases to add the new column and table.
- **While a reader is down, any readable file is kept waiting**, even one that isn't text or has the wrong layout. The retry then lists it under `failed`.
- **Reading the same file twice while the reader is down keeps it twice.** On retry, the second one is added and flagged as a duplicate.
- **A `|` inside a merchant or description is `invalid_input`**, since the layout has no way to write one.

These are also in `QUESTIONS.md`. That file is in the folder but not in the commit, because this repository's `.git/info/exclude` lists it.