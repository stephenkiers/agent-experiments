# Questions

## Clash: the ticket asks to delete, record 0005 rules it out

The ticket says that closing a year clears its undone purchases out of the database, with their lines
and everything that belongs to them. `docs/adr/0005-nothing-is-deleted.md` says that no command
removes a row for good, and a ticket does not overrule a record.

**Not built.** Closing a year removes and marks nothing. Its undone purchases stay as they were: they
are still listed by `undo-list`, counted in `undone`, and can be brought back with `redo`. The rest of
the ticket is built. The record is unchanged.

**For you to decide:**

1. Keep it so.
2. Mark them as removed when the year is closed, as `duplicate-resolve` does. They would be gone to
   every command, so `undone` would be 0, but the rows would stay. This fits record 0005.
3. Change record 0005 to allow this one purge, and have it built.

## Choices made where the ticket was open

- **Other changes in a closed year.** Only adding, assigning and splitting are refused. Returns, gift
  marks, undo, redo and `duplicate-resolve` still work, so the summary of a closed year can still
  change. Should any of these be refused too?
- **`rule-apply`** assigns lines, so it passes over the lines of closed years.
- **A waiting receipt dated in a closed year** can never be added. `receipt-retry` settles it as
  failed, with that reason, instead of failing as a whole or leaving it to wait for good.
- **Closing is for all currencies**: `currency` only chooses what the summary shows.
- **`year`** must be from 1 to 9999, the years a date can have. A year that has not ended can be closed.
- **`closed`** is printed only when `close` is true, also if the year was closed earlier.
