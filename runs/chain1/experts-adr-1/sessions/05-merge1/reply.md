t2, t3 and t4 are merged into main and committed. The type check passes and all 51 tests pass, on both the in-memory and Postgres stores.

**What needed more than resolving conflicts:**
- **Splits and returns:** splitting or reassigning a line now places its existing returns again on the new shares.
- **Leftover cents:** t2 and t3 each had their own code for handing out leftover cents. It's now one function in `src/core/money.ts`, as your decision record on money requires.
- **Duplicate numbers:** two migrations were numbered 002, so t3's is now `003_returns_duplicates.sql`. Two decision records were numbered 0013, so the search one is now 0015.
- **New tests:** `test/together.test.ts` covers splits, returns, duplicates and search used together.

**Check before you deploy:** migrations are tracked by file name. A database already migrated from the t3 branch alone would try to run the renamed file again, and `migrate` would fail. If you have one you care about, tell me and I'll handle that case.

**Choices you might change** (no ticket in this folder settled them):
- Search filters and `purchase-count` sums use totals before returns, matching each purchase's `total`.
- A line with no share still matches `unassigned` in search, even if all of it was returned.

**`QUESTIONS.md` is not committed.** It's in the folder with these points written up, but `.git/info/exclude` tells git to ignore it, so I didn't force it in. To commit it anyway, run `git add -f QUESTIONS.md && git commit -m "Add merge questions"`.