T4 is done and committed as `9ae897e`. `purchase-search` and `purchase-count` both work: all 38 tests pass (including the Postgres run), the typecheck is clean, and I checked the CLI end to end against Postgres.

**What changed**
- `src/core/search.ts` (new): the filters, `offset`/`limit`, and the per-currency count and totals.
- `src/cli/commands.ts`: wires in the two commands.
- `test/search.test.ts` (new): 15 tests covering each filter, combinations, paging, counting, and bad input.
- `docs/adr/0014-…md` (new): records that filters run in the core.

**Things to know**
- **`QUESTIONS.md` is not committed.** The file is written, but `.git/info/exclude` in this checkout ignores it, so it's not in the commit. I didn't force-add it or change the exclude. If you want it in the repo, add it yourself.
- **Decisions I made where the ticket was open** (also in `QUESTIONS.md`):
  - Only the empty string is rejected as `text`; a whitespace-only `text` is accepted.
  - `null` for an optional filter is `invalid_input`; only a missing field means "not given".
  - `purchase-count` ignores `offset` and `limit` rather than rejecting them.
  - Text matching is case-insensitive via JavaScript's `toLowerCase`, which is not locale-aware.
  - Filters run in memory over the purchases in the currency given. This is fine at this size, but it would need moving into SQL if the data grows.
- **Database:** I ran `migrate` on the folder's database, which is still empty. The CLI smoke test used a throwaway schema, which I dropped afterwards.