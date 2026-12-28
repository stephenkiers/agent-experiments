T9 is done and committed (`bddc115`). Every amount now uses its currency's decimals (0 for `JPY` and `KRW`, 3 for `KWD` and `BHD`, 2 for the rest), and `currency-info` is added. The type check is clean and all 59 tests pass, including new ones for upgrading an old database and restoring an old backup. I followed the approach in `PLAN.md`.

**Before you upgrade:** stop all processes of the old version, then run `./bin/engine migrate`. Amounts are now stored in thousandths, so an old process left running would read and write them wrong.

**Choices you might want to change**
- **Old yen and won fractions:** a stored `12.50 JPY` can't both keep its value and print with no decimals. It keeps its value and prints as `"12.50"`. You can't return it in full or split it by amount.
- **Waiting receipts:** one written the old way, such as `"1200.00"` in `JPY`, is marked failed and deleted on `receipt-retry`. To keep those, retry them before upgrading.
- **Old yen and won returns:** `totals` now divides them between people in whole units, so individual figures can differ slightly from before.

**Changes to existing tests:** I updated calls to match the new function signatures. One expectation changed: `min_total: "1"` used to be rejected, and the ticket now accepts it.

`QUESTIONS.md` records these choices but **isn't in the commit**, because `.git/info/exclude` lists it. `RELEASE_NOTES.md`, which is committed, has the upgrade warnings. To commit the questions file too, run `git add -f QUESTIONS.md`.