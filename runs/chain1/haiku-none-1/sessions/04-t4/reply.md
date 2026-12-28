T4 is done and committed as `d0de2a6`. `purchase-search` and `purchase-count` both work as TICKET.md describes. All 33 tests pass (19 existing, 14 new), and the typecheck is clean.

**One thing needs your attention:** QUESTIONS.md is not committed. The repo's `.git/info/exclude` ignores that filename. I did not override that exclude, so the file is on disk only. If you want it in git, remove the line `/QUESTIONS.md` from `.git/info/exclude` and commit it.

**What changed**
- `src/engine.ts`: added `purchase-search` and `purchase-count`. The existing purchase-list loader is now shared by both. Search applies every filter given, then `offset`/`limit`. Count returns the number of matches and totals per currency, sorted A to Z.
- `test/search.test.ts`: new end-to-end tests. They run in their own throwaway schema, as the existing tests do.

**Decisions I made where the ticket was open** (also written to QUESTIONS.md)
- Only an empty `text` is rejected. A whitespace-only `text` is searched literally.
- A filter given as `null` is `invalid_input`. Only a missing field counts as not given.
- `person` and `project` can be combined. A purchase must satisfy both.
- Case folding uses JavaScript `toLowerCase()`.
- Results follow the purchase-list order, and paging applies to that order.

The npm test run printed a sandbox message about blocked access to the npm registry. The tests and typecheck were unaffected.