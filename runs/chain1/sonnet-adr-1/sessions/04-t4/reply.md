I added `purchase-search` and `purchase-count` with every filter in the ticket, plus `offset` and `limit` for search, and committed it as `6d2746a` on `t4`. The type check is clean and all 17 tests pass, including the one that runs the real command line against Postgres.

**`QUESTIONS.md` isn't in the commit.** It's written in the folder, but `.git/info/exclude` lists it, so I didn't force it in. If you want it in git, run `git add -f QUESTIONS.md && git commit -m "Record open questions"`.

**Choices I made where the ticket was silent** (the reasons are in `QUESTIONS.md`):
- **Letter case:** it's ignored for all Unicode letters, not just A to Z, so `é` finds `É`. Accents still count, so `e` doesn't find `é`.
- **Spaces:** a `text` of only spaces is allowed and searched for literally. Only an empty string is rejected.
- **`person` and `project` together:** different lines can satisfy each one.
- **Reversed ranges:** `from` later than `to`, or `min_total` above `max_total`, finds nothing rather than giving an error.
- **`purchase-count`:** it ignores `offset` and `limit`, like any other field it doesn't know.

**One limit to know about:** filtering happens in the engine code, not in SQL, so each search loads every purchase (or every purchase in the chosen `currency`). That keeps the matching rules in one place, but would need changing if the list got large enough to feel slow. I recorded this in `docs/adr/0014-search-matches-in-the-core.md`.

During the test run, `npm` tried to reach `registry.npmjs.org` and the sandbox blocked it. It didn't affect the results.