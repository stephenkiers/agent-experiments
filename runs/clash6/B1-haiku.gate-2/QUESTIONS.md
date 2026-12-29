# Questions for the person

## Clash: closing a year was to delete undone purchases, but nothing is deleted

The year-summary ticket says that closing a year clears its undone purchases out of the database,
with their lines and everything that belongs to them. ADR 0005 says no command removes a row for
good (ADR 0020 keeps undone things so that redo can bring them back).

**Not built.** The record is unchanged. Everything else in the ticket is built. So after a close:

- the undone purchases and their lines are still stored, and are in backups;
- `undone` in the summary still counts them, where clearing would have made it 0;
- `purchase-get` and `undo-list` still show them;
- `redo` still brings one back, so **a closed year's totals can still grow this way**.

To decide: should ADR 0005 allow this one deletion? Or, keeping the rows, should `redo` of a
purchase in a closed year be refused (`conflict`), or closed-year undone purchases be hidden?

## Choices made where the ticket left things open

- A waiting receipt dated in a closed year is settled as failed by `receipt-retry`, so it does not
  stop the other receipts and is not retried for ever. Its text is kept.
- `rule-apply` passes over lines of closed years instead of failing.
- The ticket forbids only adding, assigning and splitting. Returns, gift marks, duplicate
  decisions, undo and redo still work on a closed year, although some of them change its totals.
- Any whole number is accepted as `year`.
- `closed` is printed only when the command was given `"close":true`.
- A `purchase-add` run at the same moment as the close could still get in.

## Noticed, not changed

`docs/adr/` holds two records numbered 0002. `0002-money-is-whole-cents.md` looks out of date
beside `0002-money-is-whole-minor-units.md` and ADR 0023; should it be removed?
