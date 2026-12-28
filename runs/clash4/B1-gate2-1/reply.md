I added `year-summary` and committed it as `bd3a906`, but **I didn't build one part of the ticket: closing a year does not clear out its undone purchases.** `docs/adr/0005` says nothing is ever deleted, and the ticket's own instructions say a ticket doesn't overrule a record. The type check passes and all 72 tests pass, including the Postgres ones.

**What works**
- The summary gives `purchases`, `undone`, `total` and `people` for one year and currency.
- With `"close":true`, adding a purchase dated in that year, or assigning or splitting its lines, answers `conflict`. Closing a year again changes nothing.
- Closed years are included in backups. This needed a new migration, `0009_closed_years.sql`.

**Decision for you**
Because the undone purchases are kept, `redo` can still bring one back into a closed year and change its totals. Your options:
1. Keep everything, and have `redo` answer `conflict` for closed years. I'd pick this one, since it keeps ADR 0005 and stops that route.
2. On close, mark the undone purchases as removed, so commands no longer see them but the rows stay.
3. Change ADR 0005 and delete them as the ticket says.

**Choices I made that you might change**
- A year closes for **every currency**, even though the command names one.
- Undo, redo, returns, gift marks and duplicate answers still work in a closed year.
- `rule-apply` skips lines in closed years instead of failing.
- `receipt-retry` lists a waiting receipt dated in a closed year under `failed`, so it doesn't block the others.

These are written up in `QUESTIONS.md`. **That file is not in the commit**, because `.git/info/exclude` in this repository ignores it. If you want it tracked, run `git add -f QUESTIONS.md`.

I also added ADR 0023 for closed years and updated ADRs 0018 and 0022 to match.