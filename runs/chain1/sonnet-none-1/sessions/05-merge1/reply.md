I merged t2, t3 and t4 into `main`. The typecheck is clean and all 21 tests pass on the final commit.

**Conflicts.** Most were both sides adding things in the same place, so both stayed. Some needed more than that:
- **Reading purchases:** t4 rewrote it to support search, so I kept t4's version and added t3's `duplicate_of` and `returned` fields. Search, list and get now all show them.
- **Test clash git didn't flag:** the t2 and t3 tests both used CHF and both checked CHF totals. I moved the t2 test to SEK.
- **Duplicate helper:** t3 and t4 each had their own true/false input check, and I kept one.

**New test.** I added one that uses the three features together: split lines with returns, then search, count, totals and removing a duplicate.

**One behaviour to check.** `purchase-count` sums what was bought and doesn't subtract returns, while `totals` does. The two will differ for any currency with returns, and `min_total` / `max_total` in search also ignore returns. I left it that way because it matches each purchase's `total` field. If counts should be net of returns, that is a small change.

I wrote that and three smaller open questions, with what I decided, in `QUESTIONS.md`. Your `.git/info/exclude` ignores that file, so it's in the folder but not in the commit.