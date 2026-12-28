# Questions

## Needs your decision: clearing undone purchases when a year is closed

TICKET.md asks that `year-summary` with `"close":true` clear the year's undone purchases, with
their lines and everything that belongs to them, out of the database. ADR 0005 says nothing is
deleted and no command removes a row for good. A ticket does not overrule a record, so **this part
is not built** and ADR 0005 is unchanged.

What that means today, after a year is closed:

- Its undone purchases are still stored, `purchase-get` and `undo-list` still show them, and
  `undone` in the summary still counts them.
- `redo` still brings one back. That puts a purchase back into a closed year and changes its totals.
  Had it been cleared, this could not happen.

Your choices:

1. Keep everything, and have `redo` answer `conflict` for a purchase of a closed year. An undone
   purchase then stays out of the closed year for good. ADR 0005 stays as it is.
2. On close, mark the undone purchases as removed (kept, but unknown to commands). ADR 0005 allows
   marking; `undone` would then be 0 for a closed year.
3. Change ADR 0005 to allow this one deletion, and build it as the ticket says.

## Decided while building, change if wrong

- **A year is closed for every currency**, although `year-summary` names one. The ticket speaks of
  "a purchase dated in a closed year".
- **What else a closed year stops.** Only what the ticket names: adding (`purchase-add`,
  `receipt-read`, `receipt-retry`) and assigning or splitting (`line-assign`, `line-split`,
  `rule-apply`). Undo, redo, returns, gift marks and duplicate answers work as before, so a closed
  year's summary can still change through them.
- **`rule-apply`** passes over closed years instead of failing.
- **A waiting receipt dated in a closed year** is, on `receipt-retry`, stopped from waiting, kept
  with the reason, and listed under `failed`. Failing the whole command would block every other
  waiting receipt.
- **`year`** may be any whole number; one with no purchases gives an empty summary.
- **`"closed":true`** is printed only when the call asked to close, as the ticket words it.

## Records brought up to date

The ticket adds to what these describe and goes against nothing they decided: ADR 0018
(`rule-apply` and closed years) and ADR 0022 (why a receipt stops waiting). ADR 0023 is new.
