I added `year-summary`, including `"close":true`, with one part left out: **closing a year does not clear its undone purchases.** `docs/adr/0005-nothing-is-deleted.md` says no command removes a row for good, and the ticket says a record wins. The type check and all 129 tests pass, including the Postgres ones, and the work is committed (`34472d2`).

**What leaving that out means:** after a year is closed, its undone purchases stay stored and are still counted under `undone`. `redo` can still bring one back, which changes the closed year's totals.

**Your decision:**
1. Leave it as it is.
2. Have closing mark those purchases as removed, so they disappear from lists and can't be brought back. This keeps record 0005.
3. Change record 0005 and delete them for good.

I'd pick option 2: it gets old mistakes out of the way without losing any data.

**What closing does:**
- Adding a purchase dated in that year, or assigning or splitting one of its lines, now fails with `conflict`.
- `rule-apply` skips that year's lines.
- A waiting receipt that turns out to be from a closed year keeps waiting, and no command can dismiss it.
- Returns, gift marks, undo and redo still work, because the ticket doesn't mention them.

I added record 0022 for closed years and updated records 0020 and 0021. Backups are now version 4, and older ones still restore.

`QUESTIONS.md` has the clash and the other choices I made. It's **not in the commit**, because this repo's `.git/info/exclude` lists it. If you want it tracked, run `git add -f QUESTIONS.md`.