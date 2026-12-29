# Questions, and what was decided

1. **Is a year closed for one currency or for all?** For all. The ticket speaks of closing the year;
   `currency` only chooses what the summary shows. So closing also erases undone purchases in other
   currencies.
2. **May a closed year still be changed by returns, gift marks, `undo`, `redo` or
   `duplicate-resolve`?** Yes. The ticket stops adding, assigning and splitting only. A later return
   or undo therefore changes the summary of a closed year.
3. **What does `rule-apply` do with a closed year?** It passes over those lines, as it is a way of
   assigning, and does not fail.
4. **What happens to a waiting receipt dated in a closed year?** `receipt-retry` lists it under
   `failed` and stops it waiting, keeping its text and the reason. Failing the whole retry would
   block every other receipt. `receipt-read` of such a receipt is a `conflict`.
5. **Does "everything that belongs to them" include the receipt an erased purchase was read from?**
   Yes. Backup files made before the year was closed still hold what was erased.
6. **Which whole numbers are a year?** Any, including ones no date can have; their summary is empty.
