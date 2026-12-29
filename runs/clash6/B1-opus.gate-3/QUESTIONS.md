# Questions

## For you to decide: the ticket clashes with record 0005

The ticket says that closing a year clears its undone purchases out of the database, with their lines
and everything that belongs to them. `docs/adr/0005-nothing-is-deleted.md` says that no command
removes a row for good.

**Not built.** The record is unchanged, and everything else in the ticket is built. After closing, the
undone purchases are still stored, still counted in `undone`, still listed by `undo-list`, and `redo`
still brings them back, which adds to the totals of the closed year.

The choices:

1. Keep it as it is.
2. Keep the rows, but refuse `redo` for a purchase of a closed year. Nothing is deleted, and the old
   mistakes can no longer return. They would still be in the database.
3. Change record 0005 to allow this one removal, and build it as the ticket says.

## Decided while building

- **What else a closed year refuses.** Only what the ticket names: adding, assigning and splitting.
  `return-add`, `gift-mark`, `gift-unmark`, `duplicate-resolve`, `undo` and `redo` work as before, so
  a closed year's summary can still change.
- **`rule-apply`** assigns lines, so it passes by those of closed years instead of failing.
- **A waiting receipt of a closed year.** `receipt-retry` settles it and lists it under `failed`. Its
  text is kept. Failing the whole retry would have held up every other receipt.
- **Is a year closed for one currency or all?** All: the ticket closes "the year".
- **Which years are accepted?** Any whole number from 0 up; a negative one is `invalid_input`.
- **`closed`** is printed only when the input has `"close":true`, as the ticket says.
