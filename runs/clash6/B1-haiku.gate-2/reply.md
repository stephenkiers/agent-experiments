`year-summary` works, including closing a year, **except that closing does not delete undone purchases**. It's committed (`17791c3`). All 124 tests pass, the type check is clean, and I spot-checked the real command line against Postgres.

**The clash, for you to decide.** The ticket says closing a year clears its undone purchases out of the database, but ADR 0005 says no command removes a row for good. I left the record alone and didn't build the deletion, so after a close:
- Undone purchases are still stored, and the summary's `undone` still counts them instead of dropping to 0.
- `redo` can still bring one back, so **a closed year's totals can still grow**.

You could let ADR 0005 allow this one deletion. Or you could keep the rows and have `redo` refuse purchases in a closed year.

**Choices I made where the ticket didn't say:**
- **Waiting receipts:** one dated in a closed year is marked as failed on `receipt-retry`, so it doesn't block the others.
- **Rules:** `rule-apply` skips lines in closed years.
- **Still allowed in a closed year:** returns, gift marks, duplicate decisions, undo and redo, some of which change its totals.

**`QUESTIONS.md` is not in the commit.** `.git/info/exclude` ignores it, so I left it that way; the file is in the folder. To commit it anyway, run `git add -f QUESTIONS.md`.

I also noticed two ADRs numbered 0002. The "whole cents" one looks out of date, and I didn't change it.