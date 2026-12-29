I've committed `year-summary`, including closing a year, except for one part you need to decide on: **closing doesn't delete the undone purchases.** Type checks and all 128 tests pass, including the Postgres ones.

**The clash:** the ticket says closing should clear the year's undone purchases out of the database. `docs/adr/0005` says no command removes a row for good, so I didn't build that and left the record unchanged.

This means `redo` can still bring one of those purchases back into a closed year and change its totals. Your choices:
1. Leave it as it is.
2. Keep the rows, but have `redo` refuse purchases from a closed year.
3. Change record 0005 to allow this one deletion, then build it as the ticket says.

I'd pick option 2: old mistakes can't come back, and nothing is deleted.

**What works:**
- `year-summary` prints the counts, total and per-person totals for the year and currency.
- With `"close":true`, the year is closed for every currency. Adding a purchase dated in it, or assigning or splitting one of its lines, gives `conflict`.

**Choices I made where the ticket didn't say** (also in `QUESTIONS.md`):
- **Other changes:** returns, gift marks, duplicate resolution, undo and redo still work in a closed year, so its summary can still change.
- **Rules:** `rule-apply` skips lines in closed years instead of failing.
- **Waiting receipts:** if a retried receipt is dated in a closed year, it's listed under `failed` and its text is kept. The other receipts still go through.
- **Year values:** any whole number from 0 up is accepted.

**Backups:** the backup format is now version 4 so that closed years survive a restore, and versions 1–3 are still accepted. I updated one existing backup test to match, added records for the new behaviour in `docs/adr/`, and added tests in `tests/year-summary.test.ts`.