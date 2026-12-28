t2, t3 and t4 are merged into `main`, one merge commit each plus a follow-up commit. The type check and all 59 tests pass, including the ones that run against Postgres.

**What clashed between the branches**
- **Migrations:** t2 and t3 both had a migration `0002`. The split keeps `0002`, and returns and duplicates became `0003`.
- **Decision records:** all three branches had a record `0013`. They are now `0013` split, `0014` returns, `0015` duplicates and `0016` search.
- **Duplicate helpers:** t3 and t4 each added the same boolean check and the same purchase total. One copy of each remains.
- **Renamed function:** t4 had renamed a function that t2 still used, so I updated the split code to match.

**What I added in the follow-up commit**
- **One rule for leftover cents:** splits and returns each had their own rounding code, but record 0002 wants the rule in one place. Both now use `src/core/divide.ts`. For returns, I compared old and new code on 100,000 random cases and found no differences. The existing split tests still pass.
- **Tests of the features combined:** `tests/together.test.ts` runs splits, returns, duplicates and searches on the same purchases, in memory and in Postgres.

**Check this if you have a database migrated from t3:** `migrate` will fail on it, because its migration was renumbered. The failure changes nothing in the database. An empty database, or one migrated from the old `main` or from t2, should migrate normally. I assumed no t3 database needs keeping.

`QUESTIONS.md` records this and my other decisions. One is that search filters and counts use the amount paid, before returns.