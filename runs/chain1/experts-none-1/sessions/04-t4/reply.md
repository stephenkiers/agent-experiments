I added `purchase-search` and `purchase-count` and committed them as `fca6ab2`. All 18 tests pass, including the new ones in `test/search.test.ts`, and the type check is clean.

I followed `PLAN.md`:
- **Filtering:** it happens in JavaScript over the same list `purchase-list` builds, so the shape and order match and no database migration is needed. Every call loads all purchases, which the plan accepted but will slow down as data grows.
- **Shared logic:** search and count use one filter, so they can't disagree about which purchases match.

I wrote the open questions and my decisions to `QUESTIONS.md`. The ones most worth checking:
- `null` in a filter is `invalid_input`, not treated as left out.
- Different lines of one purchase can satisfy different filters.
- Text search ignores case but not accents, so `e` doesn't find `é`.
- `purchase-count` ignores `offset` and `limit`, even if they are badly formed.

`QUESTIONS.md` is not in the commit: this repository's `.git/info/exclude` lists it, along with `TICKET.md` and `PLAN.md`, and I left that as it is. The file is in the folder.

The sandbox also blocked one connection to `registry.npmjs.org` during the test and type-check run, probably npm checking for updates. It didn't affect the results.