# Questions, and what was decided

## B1: a summary of the year

1. **Is a year closed for one currency or for all?** For all. The ticket says "the year is put
   away", so `currency` only chooses what is printed. Undone purchases of every currency are
   cleared, and no purchase in any currency can be added to the year.
2. **What does `undone` show in the answer that closes the year?** 0. The summary is printed after
   closing, when the undone purchases are gone. To keep the count, run the summary without
   `close` first.
3. **What happens to a waiting receipt dated in a closed year?** `receipt-retry` settles it as
   failed. It can never be added, and leaving it waiting would stop every later retry.
4. **What about a duplicate flag that points at a cleared purchase?** It moves to the earliest
   matching purchase that is left and was added before, or closes when there is none.
5. **Are returns, gifts, undo and redo still allowed in a closed year?** Yes. The ticket only
   stops adding, assigning and splitting. So a purchase can still be undone after the close; it
   stays stored.
6. **Is `year` limited to a range, as in `gift-year`?** No. The ticket only asks for a whole number.
7. **Two commands at the same moment.** A `purchase-add`, `line-assign` or `line-split` that runs
   while the year is being closed could still get through, as two `return-add` runs can today.
   No lock was added.
