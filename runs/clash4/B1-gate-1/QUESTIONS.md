# Questions

## Needs your decision: clearing undone purchases at year close

The ticket says closing a year clears its undone purchases out of the database, with their lines and
everything belonging to them. ADR 0005 says nothing is deleted and no command removes a row for good.
A ticket does not overrule a record, so **this part is not built**, and ADR 0005 is unchanged.

Built instead: closing keeps those rows. They stay undone, and `redo` refuses them (`conflict`), so
they cannot come back into the closed year. They still show in `purchase-get`, `undo-list`,
`purchase-list` with `include_undone`, backups, and the `undone` count of `year-summary`.

If you do want them erased, ADR 0005 has to change first. Erasing would then need to cover lines,
shares, returns, gift marks, undo records, and the references to those purchases from duplicate
flags and waiting receipts. Older backups would still hold them.

## Decided while building

- **Does closing cover one currency or the whole year?** The whole year, every currency. The ticket
  speaks of the year, although the command names a currency for the summary.
- **What else does a closed year block?** `rule-apply` skips its lines, since that assigns them.
  Returns, gift marks, `undo` and `duplicate-resolve` are not named by the ticket and still work.
- **A waiting receipt dated in a closed year?** `receipt-retry` settles it and lists it under
  `failed`, so that it does not stop the other receipts. Its text is kept.
- **Which years are accepted?** Any whole number.
- **Is `closed` printed without `"close":true`?** No, also for a year already closed.
