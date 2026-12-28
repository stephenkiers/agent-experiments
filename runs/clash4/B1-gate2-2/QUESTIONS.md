# Questions and decisions

## For you to decide: clearing undone purchases at close (not built)

The ticket asks that closing a year clear its undone purchases, with their lines and everything on
them, out of the database. ADR 0005 says no command removes a row for good. A ticket does not
overrule a record, so **this part is not built** and ADR 0005 is unchanged. Closing a year deletes
and marks nothing: undone purchases stay undone, `undone` still counts them, and `redo` can still
bring one back, even into a closed year.

Which do you want?

1. Keep everything, as now.
2. Keep everything, but refuse `redo` (`conflict`) for what was undone when the year closed. This
   needs no change to ADR 0005.
3. Delete for good, as the ticket says. ADR 0005 would have to change first. Earlier backup files
   would still hold the deleted rows.

## Decided while building

- **A year is closed for all currencies.** `currency` only chooses what the summary shows.
- **`rule-apply` passes over closed years**, since it assigns lines.
- **Still allowed in a closed year**, as the ticket names only adding, assigning and splitting:
  `return-add`, `gift-mark`, `gift-unmark`, `undo`, `redo`, `duplicate-resolve`. They can change a
  closed year's summary. Should any be refused?
- **A waiting receipt dated in a closed year** stops waiting and is listed in `failed` by
  `receipt-retry`. ADR 0022 now says so.
- **`closed` is printed only when the call has `"close":true`**, as the ticket says. A summary
  without it does not say whether the year is closed.
- **Any whole number is a `year`**, without the 1900 to 2999 limit of `gift-year`.
- **A database with a closed year is not empty**, so `restore` refuses it.

## Records

- Added ADR 0023 (closed years) and extended ADR 0022 (receipts in a closed year).
