# Questions for the person

## Clash: clearing out undone purchases at year close (needs your decision)

TICKET.md says closing a year clears that year's undone purchases out of the database, with their
lines and everything that belongs to them. `docs/adr/0005-nothing-is-deleted.md` says no command
removes a row for good. A ticket does not overrule a record, so **the clearing is not built** and
the record is unchanged. Closing a year does everything else the ticket asks.

As a result, after a close:

- `undone` in `year-summary` still counts those purchases;
- `purchase-get`, `purchase-list` with `include_undone` and `undo-list` still show them;
- `redo` still brings one back, which changes the closed year's totals.

Which should hold? (a) Keep them, as now. (b) Keep the rows but hide them, by marking them removed
when the year is closed; ADR 0005 allows marking. (c) Delete them, which needs ADR 0005 changed
first. With (a), should `redo` of a purchase in a closed year be refused?

## Decided while building; say if you want otherwise

- `rule-apply` passes over lines in closed years instead of failing.
- `receipt-retry` settles a waiting receipt dated in a closed year as failed, so it does not stop
  the receipts after it.
- Returns, gifts, undo, redo and duplicate decisions are still allowed in a closed year, because
  the ticket does not rule them out.
- The closed-year check and the write are separate steps, so a `purchase-add` run at the same
  moment as the close could still get in. Is that worth locking against?

## Found while working, not changed

- `backup` leaves out gift marks (`line_gifts`) and waiting receipts (`receipts_waiting`), so a
  restore loses them. This goes against ADR 0021. It was like this before this ticket.
