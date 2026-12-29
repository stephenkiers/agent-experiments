# Questions

## For you to decide: clearing undone purchases clashes with record 0005

The ticket says that closing a year clears the undone purchases of that year out of the database, with
their lines and all that belongs to them. `docs/adr/0005-nothing-is-deleted.md` says that no command
removes a row for good. A ticket does not overrule a record, so **this part is not built** and the
record is unchanged. The rest of the ticket is.

What that means now: after a year is closed its undone purchases are still stored, `undo-list` still
shows them, `undone` in the summary still counts them, and `redo` still brings one back, which changes
the totals of the closed year.

Your choices:

1. Keep record 0005 and leave it as it is now.
2. Keep record 0005, and have closing mark those purchases as removed (as `duplicate-resolve` does).
   They would disappear from every list and could not be brought back, but stay in the database.
3. Change record 0005 to allow this one case, and have closing delete them for good.

## Decided while building

- **May a purchase of a closed year be undone or brought back, returned, marked as a gift, or resolved
  as a duplicate?** Yes. The ticket names only adding, assigning and splitting.
- **What does `rule-apply` do with lines of a closed year?** It leaves them alone and does not count
  them; it does not fail.
- **What happens to a waiting receipt that turns out to be of a closed year?** `receipt-retry` leaves
  it waiting and counts it under `waiting`. It stays in `receipt-waiting`, and no command can dismiss it.
- **Is a year closed for one currency or for all?** For all. `currency` only chooses the summary.
- **Which years are allowed?** Any whole number, also one with no purchases or one that is not over.
  There is no command to open a closed year again.
- **Does the summary without `close` say that a year is closed?** No. `closed` is printed only when
  `close` is true.
