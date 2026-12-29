# Questions

## Clash: clearing out undone purchases (needs your decision)

TICKET.md says closing a year clears its undone purchases out of the database, with their lines
and everything that belongs to them. `docs/adr/0005-nothing-is-deleted.md` says no command removes
a row for good. A ticket does not overrule a record, so **this part is not built** and the record is
unchanged. Closing a year deletes nothing.

What you will see because of this:

- Those purchases are still in `purchase-get`, `purchase-list` with `include_undone`, `undo-list`
  and backups.
- `year-summary` still counts them in `undone`, including in the summary printed by `close`. Had
  they been cleared, that count would be 0 right after closing.

If you want them deleted, ADR 0005 has to change first; then closing can delete them.

## Decided along the way

1. **Can a purchase that was undone when its year closed be redone?** No (`conflict`). The ticket
   expects it to be gone, and redo would put a purchase into a closed year. One undone *after* the
   close can be redone, because it was in the year when it was closed.
2. **A waiting receipt dated in a closed year.** `receipt-retry` lists it under `failed` and stops
   it waiting. It is kept, with the reason. Failing the whole retry would block every other receipt.
3. **`rule-apply` in a closed year.** It skips those lines, since they can no longer be assigned.
4. **Other changes in a closed year** (returns, gift marks, undo, `duplicate-resolve`, rules added
   later) still work. The ticket does not forbid them. They can change what the summary of a closed
   year says.
5. **Which years can be closed?** Any whole number, including the current or a future year. There
   is no command to reopen one.
