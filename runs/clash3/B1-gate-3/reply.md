I've added `year-summary`, with and without `"close":true`, and committed it. One part of the ticket is deliberately not built. All 71 tests pass, including the Postgres ones, and the type check is clean.

**Needs your decision: undone purchases aren't cleared out.** The ticket says closing a year should delete them from the database, but `docs/adr/0005-nothing-is-deleted.md` says no command removes a row for good. The contract says a ticket doesn't overrule a record, so they stay stored and undone, and the `undone` count still includes them. Your options are:
1. Keep it as it is.
2. Mark them as removed, which the record allows. They would disappear from the commands but stay in the database.
3. Change the record to allow real deletion.

**What works:**
- The summary shows purchases, undone purchases, the total and each person's total for that year and currency.
- Closing a year blocks adding purchases dated in it, and assigning or splitting their lines (`conflict`).
- Closing an already closed year changes nothing.

**Choices I made where the ticket didn't say** (also in `QUESTIONS.md`):
- `redo` is refused for a purchase that was undone when its year was closed, since bringing it back would add to that year.
- `undo`, returns, gift marks and duplicate answers still work in a closed year, so **its totals can still change**.
- `rule-apply` skips lines in closed years.
- `receipt-retry` marks a waiting receipt dated in a closed year as failed, and still reads the others.

I also added a database migration for closed years, a new record (`0023`) describing how closing works, and one sentence to record `0020` about the `redo` exception.

The sandbox blocked a connection to `registry.npmjs.org` while I ran the checks. Nothing needed it.