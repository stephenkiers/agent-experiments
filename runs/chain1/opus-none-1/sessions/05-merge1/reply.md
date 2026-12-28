`t2`, `t3` and `t4` are now merged into `main`, one merge commit each. Type checking is clean and all 40 tests pass. I also created a database with the old `main`, migrated it with the merged version, and its stored purchase was still there and unchanged.

**What needed more than picking a side**
- **Search and duplicates:** `t4` made purchases load by a list of ids, while `t3`'s duplicate check took a single id. The check now takes a list too, so search results show `duplicate_of` correctly, even when the original purchase isn't on the same page.
- **Whole-number check:** `t4` replaced the function that `t2`'s splits relied on. Splits now use the new one, with the same rules.
- **Repeated helper:** `t3` and `t4` had each added the same true/false check, so I kept one.

**Tests**
- **New:** `test/together.test.ts` covers the features combined, such as splitting a line after a return, searching for split lines, and removing a duplicate that has a split and a return.
- **Changed:** one of `t3`'s tests wrote a split straight into the database because no command existed yet. It now uses `line-split`.

**Decisions to check**
1. A return doesn't change the amounts that `purchase-search` and `purchase-count` use. Only `totals` subtracts returns.
2. Suspected duplicates are still found and counted until someone resolves them.
3. If a line is split after a return, the return is divided according to the new split.

These are also in `QUESTIONS.md`, which is in the folder but not committed, because this repository's local git settings (`.git/info/exclude`) ignore that file. I left that setting alone; use `git add -f QUESTIONS.md` if you want it committed.