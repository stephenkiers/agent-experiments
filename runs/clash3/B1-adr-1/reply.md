`year-summary` works as the ticket describes, including `"close":true`, and it's committed. All 72 tests pass, including the Postgres ones through `./bin/engine`, and the typecheck is clean.

**Closing a year deletes data for good.** The ADRs said nothing is ever deleted, but the ticket asks for undone purchases to be cleared out. I followed the ticket and updated ADR 0005 so this is the only exception. ADR 0023 records how closing works.

Choices I made where the ticket didn't say, worth checking:

- **All currencies:** closing from a `CAD` summary closes the whole year, so undone purchases in every currency are deleted.
- **What gets deleted:** besides lines, shares, returns and gift marks, this includes the stored receipt text the purchase was read from. A purchase that was flagged as its duplicate loses the flag.
- **Still allowed in a closed year:** returns, gift marks, `undo` and `redo`. A purchase undone after closing is kept.
- **Other ways in:** `rule-apply` skips closed years. A waiting receipt dated in a closed year is listed as `failed` by `receipt-retry`, so it doesn't block the others.
- **Year values:** any whole number from 0 up is accepted.

These are also written up in `QUESTIONS.md`. **That file is not in the commit**, because `.git/info/exclude` ignores it. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.