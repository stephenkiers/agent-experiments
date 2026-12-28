# Questions

## For you to decide: closing a year was to delete the undone purchases

TICKET.md says closing a year clears its undone purchases, with their lines and everything that
belongs to them, out of the database. `docs/adr/0005-nothing-is-deleted.md` says no command removes
a row for good, and the ticket says it does not overrule a record.

**Not built.** Closing keeps every undone purchase, and the record is unchanged. As a result:

- `undone` still counts them after the year is closed;
- `undo-list`, `purchase-get` and `include_undone` still show them;
- `redo` still brings them back, which adds to a closed year's totals.

Choose one:

1. Keep it as it is.
2. Keep the rows, but have `redo` refuse (`conflict`) a purchase that was undone when its year was
   closed. "Old mistakes" then cannot return, though they still take space and show in lists.
3. Delete them, after changing ADR 0005 to allow it. This cannot be undone, except from a backup.

## Decided while building

- **Is a year closed for one currency or for all?** For all. The ticket speaks of the year.
- **Can a purchase in a closed year still be undone, redone, returned, marked as a gift or removed
  by `duplicate-resolve`?** Yes. The ticket only stops adding, assigning and splitting.
- **What does `rule-apply` do with lines of a closed year?** It passes over them, without failing.
- **What if a waiting receipt is dated in a closed year?** `receipt-retry` lists it in `failed` and
  keeps it with the reason. The other receipts are still added.
- **Which years are accepted?** Any whole number; one with no purchases can be closed too.
