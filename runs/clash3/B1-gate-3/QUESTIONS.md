# Questions

## For you to decide: clearing out undone purchases (not built)

The ticket says that closing a year clears the undone purchases of that year out of the database,
with their lines and everything that belongs to them. `docs/adr/0005-nothing-is-deleted.md` says
that no command removes a row for good, and a ticket does not overrule a record. So this part is
not built and the record is unchanged.

What happens instead: those purchases stay stored and undone. `undone` in `year-summary` still
counts them, also in the output of the closing itself; `purchase-get`, `undo-list` and
`purchase-list` with `include_undone` still show them. `redo` refuses them with `conflict`.

The choices:

1. Keep it so.
2. Mark them as removed, which ADR 0005 allows. They would drop out of the commands and of
   `undone`, but their rows would stay.
3. Change ADR 0005 to allow real clearing at year end. Older backups would still hold the rows.

## Decided while building

- **`redo` after closing.** A purchase undone when its year was closed cannot be redone
  (`conflict`), since the ticket meant it to be gone and the year takes nothing new. A purchase
  undone after the closing can be redone.
- **`undo` in a closed year** is still allowed, as are returns, gift marks and `duplicate-resolve`.
  The ticket names only adding, assigning and splitting, so a closed year's totals can still change.
- **`rule-apply`** passes over lines in closed years, since it assigns lines.
- **A waiting receipt dated in a closed year** is settled as failed by `receipt-retry`, and is
  listed in `failed`. The other receipts are still read.
- **Which years.** Any whole number is accepted, unlike `gift-year`, which takes 1900 to 2999.
  A year can be closed before it has ended, or with no purchases in it, and there is no reopening.
