# Questions and what was decided

1. **ADR 0005 said nothing is deleted; the ticket asks for undone purchases to be cleared out.**
   The ticket wins, for this one case. They are deleted for good, and ADR 0005 now says so.
2. **Does closing from a `CAD` summary close other currencies too?** Yes. A year is closed, not a
   year in one currency, so undone purchases in every currency are cleared.
3. **What else "belongs" to a cleared purchase?** Also the stored text of the receipt it was read
   from, and the duplicate flag on any purchase that was a copy of it.
4. **May a purchase in a closed year still be undone, redone, returned on, or marked as a gift?**
   Yes; the ticket only stops adding, assigning and splitting. One undone after the close shows in
   `undone` and is not cleared, since closing again changes nothing.
5. **`rule-apply` also assigns lines.** It passes over closed years without failing.
6. **A waiting receipt turns out to be dated in a closed year.** `receipt-retry` lists it under
   `failed` and keeps it with the reason, so the other receipts still go through.
7. **Which years are accepted?** Any whole number from 0 up (`gift-year` keeps its own range).
