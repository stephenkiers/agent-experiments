# Questions

## For you to decide: closing a year was to delete the undone purchases

The ticket says that `"close":true` clears the year's undone purchases out of the database, with
their lines and everything that belongs to them. ADR 0005 says that nothing is deleted and that no
command removes a row for good.

**Not built.** The year is closed, but its undone purchases stay as they were: still undone, still
counted in `undone`, still shown by `purchase-get`, `undo-list` and `include_undone`, and still able
to be brought back with `redo`. ADR 0005 is unchanged. If you want the deleting, ADR 0005 has to
say so first.

## What the ticket left open

- **`redo` in a closed year.** The ticket did not need to say, since the undone purchases would have
  been gone. They are kept, so `redo` still works, and it changes what the closed year's summary
  says. Its lines still cannot be assigned or split. Should `redo` be a `conflict` there?
- **Other changes in a closed year.** Only adding, assigning and splitting are refused. `undo`,
  `redo`, returns, gift marks and `duplicate-resolve` work as before, so a closed year's summary can
  still change.
- **`rule-apply`** assigns lines, so it passes over the lines of closed years.
- **A waiting receipt dated in a closed year** can never be added. `receipt-retry` stops it waiting,
  keeps it with the reason, lists it under `failed`, and goes on with the others.
- **Which years.** Any whole number that JavaScript holds exactly is accepted, including a year with
  no purchases or one still to come. Closing cannot be taken back.
