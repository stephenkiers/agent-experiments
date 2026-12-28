# Questions

## For you to decide: clearing out undone purchases

TICKET.md says that closing a year clears its undone purchases out of the database, with their lines
and everything that belongs to them. ADR 0005 says no command removes a row for good. As the ticket
instructs, that part is **not built** and the record is unchanged. The rest of closing is built.

What this means today: after a close, the undone purchases are still stored, `year-summary` still
counts them in `undone`, `purchase-get` and `undo-list` still show them, and `redo` can bring one
back into the closed year (its lines then cannot be assigned or split).

The choices:

1. Keep it so.
2. Keep the rows, but mark those purchases removed at close, so every command treats them as gone.
   This fits ADR 0005, but they can no longer be brought back.
3. Keep them undone, and have `redo` answer `conflict` for a purchase in a closed year.
4. Change ADR 0005 to allow this one deletion, and build it as the ticket says.

## Decided while building

- **Is a year closed for one currency or all?** All. The ticket puts "the year" away.
- **May `redo` bring a purchase back into a closed year?** Yes. The ticket does not forbid it, and
  refusing would make an `undo` done after the close permanent.
- **What else still works in a closed year?** Returns, gift marks, `undo`, `redo` and
  `duplicate-resolve`. The ticket forbids only adding, assigning and splitting. So a closed year's
  totals can still change.
- **`rule-apply` and a closed year.** It passes over those lines, since it would be assigning them.
- **A waiting receipt dated in a closed year.** `receipt-retry` stops it waiting, keeps it with the
  reason and lists it under `failed`, so that it does not block the others.
- **Which years are accepted?** Any whole number, as the ticket says, unlike `gift-year`.
- **Is `closed` printed without `close:true`?** No, also when the year is closed.
