# Questions, and what was decided

## year-summary

- **Is a year closed for one currency or for all?** For all: the ticket speaks of "the year", and of any
  purchase dated in it. `currency` only says what the summary counts.
- **Closing clears rows for good, against record 0005 ("nothing is deleted").** The ticket asks for it,
  so the record was changed. It cannot be taken back, except from a backup made before.
- **What belongs to a cleared purchase?** Also the duplicate cases it is part of (the other purchase
  stays) and the settled receipt it came from, with the receipt's text.
- **What else does a closed year refuse?** Only what the ticket names. Returns, gift marks, undo, redo and
  `duplicate-resolve` still work, so a purchase undone after the closing stays undone and is counted
  in `undone`; closing again does not clear it.
- **`rule-apply` and a closed year?** It passes those lines by rather than failing.
- **A waiting receipt of a closed year?** `receipt-retry` settles it as `failed`, so it does not wait for
  ever or stop the others. Its text is kept.
- **Which years are accepted?** Any whole number that JSON holds exactly; one without purchases gives zeros.
- **Is `closed` printed without `close:true`?** No, also for a year that is closed.
