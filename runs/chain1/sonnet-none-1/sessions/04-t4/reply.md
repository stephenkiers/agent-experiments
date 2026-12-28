Both commands from the ticket are built, tested and committed; I'm writing up the summary now.

`purchase-search` and `purchase-count` are in as `4234f3e`, with every filter from the ticket plus `offset` and `limit`. The type check and all 12 tests pass, including a new command-line test for search and count. No schema migration was needed.

- **Where it is:** the query is in `src/store.ts`, the input checks are in `src/validate.ts`, and `purchase-list` and `purchase-get` now use the same query as search.
- **Letter case:** text search ignores capitals beyond English too (`Ö`/`ö`, Greek sigma), and `ß` also matches `ss`. Accents still count.
- **Choices to check:** `QUESTIONS.md` records what the ticket left open. For example, a `text` of only spaces is allowed, and `null` in a filter is `invalid_input`.