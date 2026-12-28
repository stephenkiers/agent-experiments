# Questions and decisions

## year-summary (B1)

1. **Is a closed year closed in every currency?** Yes. The ticket speaks of closing the year, and
   only the printed summary is per currency. So closing deletes that year's undone purchases in all
   currencies.
2. **What is `undone` in the summary printed by the closing call?** 0, because the year is put away
   first and the undone purchases are then gone.
3. **May a purchase in a closed year still be undone or redone, have returns added, or be marked as a
   gift?** Yes. The ticket forbids only adding, assigning and splitting. A purchase undone after the
   close is kept, since closing a closed year changes nothing.
4. **What does `rule-apply` do with lines of a closed year?** It passes over them without failing.
5. **A waiting receipt turns out to be dated in a closed year.** `receipt-retry` lists it under
   `failed`, keeps the reason, and reads the others. Failing the whole command would block them all.
6. **What belongs to a cleared purchase?** Also the receipt it was read from (with the file's text),
   and a duplicate flag on another purchase that points at it.
7. **Which whole numbers are a year?** Any, as the ticket says. A year with no purchases has an
   empty summary.
8. **Does a summary without `close` say whether the year is closed?** No; only the listed fields.
