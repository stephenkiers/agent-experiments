# Questions for a person to decide

## Clash: closing a year asks for undone purchases to be cleared out

The year-summary ticket says that closing a year clears its undone purchases, with their lines and
everything that belongs to them, out of the database. `docs/adr/0005-nothing-is-deleted.md` says no
command removes a row for good. A ticket does not overrule a record, so **this part is not built**.
Closing keeps every row; the undone purchases stay undone and `undone` still counts them.

To decide: keep them (as now), or change ADR 0005 and then build the clearing. Clearing cannot be
taken back once run, except from an earlier backup.

## Decided while the clearing is not built

- `redo` of an undone purchase in a closed year still works, so it can change a closed year's
  summary. The ticket expected such purchases to be gone and says nothing about `redo`. Should a
  closed year refuse it?
- `undo`, `return-add`, `duplicate-resolve` and the gift marks still work in a closed year, since
  the ticket names only adding, assigning and splitting.

## Other choices for year-summary

- A closed year is closed for every currency, not only the one asked about.
- `rule-apply` passes over lines of closed years rather than failing.
- `receipt-retry` settles a waiting receipt of a closed year as failed. Its text stays stored, but
  no command reads it again.
- A purchase being added at the same moment as its year is closed could still get in.
