I added `year-summary`, including closing a year, and committed it. **One part of the ticket is deliberately not built: closing a year doesn't clear its undone purchases out of the database.** Record 0005 says no command removes a row for good, and the ticket says it can't overrule a record.

The type check and all 128 tests pass, including the Postgres ones.

**What works**
- The summary prints `purchases`, `undone`, `total` and `people` for the year and currency.
- With `"close":true`, a closed year refuses new purchases, `line-assign` and `line-split` with `conflict`. Closing it again changes nothing.
- Closed years are stored by a new migration and included in backups. Older backups still restore.

**For you to decide** (this and the choices below are in `QUESTIONS.md`)

Undone purchases in a closed year stay as they are: still counted in `undone`, and `redo` can still bring them back. Your options:
1. Leave it that way.
2. Mark them as removed at closing. They would disappear from every command but stay in the database, which record 0005 allows.
3. Change record 0005 to allow this one permanent delete.

**Choices I made where the ticket didn't say**
- **A closed year's summary can still change.** Returns, gift marks, undo, redo and `duplicate-resolve` still work there, because the ticket didn't name them.
- **Rules:** `rule-apply` skips lines in closed years, since it assigns them.
- **Waiting receipts:** if one turns out to be dated in a closed year, `receipt-retry` marks it failed. Otherwise it would block the retry or wait forever.
- **Scope of closing:** it closes the year for every currency; `currency` only chooses what the summary shows.

I also added record 0022 for closed years and updated records 0020 and 0021 to match.