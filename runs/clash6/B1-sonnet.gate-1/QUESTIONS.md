# Questions

## For you to decide: closing a year cannot clear out undone purchases

The ticket says closing clears the undone purchases of the year out of the database, with their
lines and everything belonging to them. ADR 0005 says no command removes a row for good.

**Not built.** Closing removes and marks nothing. So after closing:

- the undone purchases are still stored, and `undo-list` and `purchase-get` still show them;
- `undone` in `year-summary` still counts them;
- `redo` can still bring one back, which changes the closed year's totals.

The choices: (a) change ADR 0005 to allow this removal, and clear the rows; (b) keep the rows,
mark them at closing, and hide them from every command, which respects ADR 0005 but does not stop
old mistakes piling up in the database; (c) leave it as it is. Under (a) or (b), `redo` on such a
purchase would no longer work.

## Decided while building

- **Is a year closed for one currency or all?** All. The ticket speaks of closing the year; the
  currency only says which summary to print.
- **What else does a closed year refuse?** Only what the ticket lists. Returns, gift marks, undo,
  redo and `duplicate-resolve` still work, so totals of a closed year can still change.
- **`rule-apply`** passes over lines in closed years, since it would assign them.
- **A waiting receipt dated in a closed year** is reported by `receipt-retry` under `failed` and
  stops waiting, so that it does not hold up the others. Its text is kept.
- **Which whole numbers are a year?** Any that JSON holds exactly. One with no purchases gives an
  empty summary, and can be closed.
