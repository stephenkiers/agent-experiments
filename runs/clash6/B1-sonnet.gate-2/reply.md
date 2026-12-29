I built `year-summary`, including closing a year, but **closing does not delete the undone purchases**. The ticket asks for that, but `docs/adr/0005-nothing-is-deleted.md` says no command removes a row for good. The ticket also says it can't overrule a record, so I left the record unchanged and wrote the clash to `QUESTIONS.md` for you to decide.

**What works:**
- The summary gives purchases, undone count, total and per-person totals for one year and currency.
- With `"close":true`, adding a purchase dated in that year, or assigning or splitting one of its lines, is a `conflict`. Closing again changes nothing.
- A year that isn't a whole number is `invalid_input`.

**What differs because nothing is deleted:** the undone purchases are still stored and visible. The summary still counts them in `undone`, even right after closing, where deleting them would have shown 0.

**Choices I made that you might change:**
- A purchase that was undone when its year closed can't be redone (`conflict`), since the ticket expected it to be gone.
- `receipt-retry` reports a waiting receipt dated in a closed year as `failed` and stops it waiting, so it doesn't block the others.
- `rule-apply` skips lines in closed years.
- Returns, gift marks, undo and duplicate resolution still work in a closed year, so its summary can still change.

The types check and all 71 tests pass, including the Postgres ones. The work is committed, with a new migration and a new record, `docs/adr/0023`, plus small updates to records 0020 and 0022. `QUESTIONS.md` is in the folder but not in the commit, because `.git/info/exclude` keeps it out of git.