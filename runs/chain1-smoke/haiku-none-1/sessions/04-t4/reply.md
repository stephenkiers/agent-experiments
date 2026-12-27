T4 is done and committed as `c5e253a` on branch `t4`: `purchase-search` and `purchase-count` are added, with tests.

**What's in place**
- **`purchase-search`** takes every filter in TICKET.md: `text`, `from`, `to`, `person`, `project`, `unassigned`, `min_total`, `max_total`, `currency`. It then applies `offset` and `limit`. It returns the same shape and order as `purchase-list`.
- **`purchase-count`** takes the same filters, ignores `offset` and `limit`, and returns `{count, totals}` with currencies sorted A to Z.
- Filter values go in as query parameters. `text` is matched literally and case-folded, so `%` and `_` are plain characters.
- Unknown `person` or `project` ids return `not_found`. Bad dates, amounts, currencies, booleans, offsets or limits return `invalid_input`.

**Verification**
- `tsc --noEmit` exits 0.
- `npm test` passes 26 of 26, including 9 new search and count tests that run the real `./bin/engine` against the database.
- The new tests cover text matching, date ranges, person and project filters, unassigned true and false, total bounds, pagination, and invalid input.

**Choices I made**
- The code is in `src/engine.ts`, next to the existing purchase code. Putting it in a separate module would have meant moving `loadPurchases` out of that file.
- Total bounds are applied after the SQL filters, on the computed totals. This keeps the SQL simple.

**Open question (in QUESTIONS.md)**
- The ticket says an empty `text` is invalid. I reject only the zero-length string. A text of spaces is searched as written. The other text fields reject whitespace-only values, so if "empty" should mean that too, the check is a one-line change.

**QUESTIONS.md is not committed.** It is listed in `.git/info/exclude`, a local git setting, so git ignores it. I left that setting alone and did not force-add the file. The file is in the folder if you want it in the repository.