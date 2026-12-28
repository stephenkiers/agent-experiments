`purchase-search` and `purchase-count` now work as the ticket describes, including every filter, `offset`/`limit` and the per-currency totals. All 23 tests and the type check pass, and the work is committed on branch `t4`.

The new logic is in `src/search.ts` and its tests are in `test/search.test.ts`. The database schema didn't change. Text matching runs in Node rather than in Postgres, so letters like `É` or `Σ` match whatever locale the database uses.

I decided these points where the ticket was silent, and wrote them up in `QUESTIONS.md`:

- **Spaces:** a `text` made only of spaces is allowed and searched for as is.
- **Accents:** they count, so `cafe` does not find `Café`, but `CAFÉ` does.
- **`person` and `project` together:** both can be given, and different lines of the purchase may satisfy each.
- **Reversed ranges:** if `from` is after `to`, or `min_total` is above `max_total`, nothing is found and it is not an error.
- **`offset` and `limit` in `purchase-count`:** they are ignored, even when their values are invalid.

`QUESTIONS.md` is not in the commit, because this repository's local git exclude list (`.git/info/exclude`) names it. The file is in the folder.