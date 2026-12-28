`purchase-search` and `purchase-count` both work as the ticket describes, with every filter plus `offset` and `limit`. The type check and all 36 tests pass, including runs of the real `./bin/engine` against Postgres. The work is committed on `t4`.

**How it works**
- The filter rules are in one place, `src/core/purchase-filter.ts`, and both commands use them. The two commands themselves are in `src/core/search.ts`.
- Matching happens in the engine, not in SQL, so which letters count as the same doesn't depend on the database's language settings. The cost is that each search reads every purchase, or every purchase in the currency if one is given. I recorded this in `docs/adr/0013-search-filters-are-decided-in-the-core.md`.

**What I decided where the ticket was silent**
- `text` may be only spaces; only an empty text is refused.
- `person` and `project` can be given together, and the shares may be on different lines.
- A range that is the wrong way round, such as `from` after `to`, finds nothing and is not an error.
- Accents matter: `é` and `e` are different, but `É` and `é` are the same.
- `purchase-count` ignores `offset` and `limit`, even when their values are invalid.

These are written up in `QUESTIONS.md`. Git is set to ignore that file here, so it is in the folder but not in the commit.

**An existing flaw I left alone:** if an id contains a NUL character and a field checked after it is also invalid, the engine reports `not_found` instead of `invalid_input`. `purchase-add` already did this. In the new commands it only happens when `person` has such an id and `project` is also invalid.