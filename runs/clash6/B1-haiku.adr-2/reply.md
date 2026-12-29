`year-summary` is built and committed as `449a076`, including `close`. The type check passes, all 126 tests pass on both the in-memory store and Postgres, and a short run through `./bin/engine` behaved as the ticket describes.

**Choices I made where the ticket was silent** (all in `QUESTIONS.md`):
- **Closing covers every currency.** It clears that year's undone purchases in all currencies and blocks new ones in any of them. `currency` only chooses what gets printed.
- **`undone` is 0 in the closing answer**, because the summary is printed after those purchases are deleted. Run it without `close` first if you want the count.
- **Indirect routes are covered too.** `rule-apply` skips lines in a closed year. `receipt-retry` marks a waiting receipt from a closed year as failed, rather than letting it block every later retry.
- **Other actions still work in a closed year**, including returns, gift marks, undo and redo.
- **Simultaneous commands aren't locked out.** An add, assign or split running at the same moment as a close could still get through.

The deletion is permanent and there's no command to reopen a year. It contradicted the "nothing is deleted" record, so I rewrote that record (0005), added 0024 for closed years and updated the other affected ones.

`QUESTIONS.md` is on disk but not in the commit, because `.git/info/exclude` excludes it.

**A problem I noticed and didn't fix:** `backup` appears to leave out gift marks and waiting receipts, so a `restore` would lose them. Those two tables are missing from the list in `src/storage/postgres/postgres-store.ts`. I found this by reading the code, not by running it. It predates this ticket, but it's worth a ticket of its own.