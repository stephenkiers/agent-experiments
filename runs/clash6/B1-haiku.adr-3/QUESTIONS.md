# Questions and what was decided

## Year summary and closing a year

- **The ticket deletes, ADR 0005 said nothing is deleted.** The ticket was followed: undone
  purchases are removed for good when their year is closed. ADR 0005 now names this exception.
- **Does `currency` limit what closing does?** No. A year is closed, and its undone purchases
  cleared, for every currency. The currency only chooses what the summary counts.
- **Can a closed year be opened again?** No command does that.
- **A waiting receipt dated in a closed year.** `receipt-retry` settles it as failed, since it can
  never be added. Its text stays in the database.
- **A kept purchase flagged as a copy of a cleared one.** The flag is dropped.
- **`rule-apply` and lines of a closed year.** They are passed over; the command does not fail.
- **Returns, gifts, duplicate decisions, undo and redo in a closed year.** Still allowed, as the
  ticket does not forbid them. A purchase undone after the close stays, and can be redone.
- **Purchases removed as duplicates.** They are not undone, so closing keeps them.
