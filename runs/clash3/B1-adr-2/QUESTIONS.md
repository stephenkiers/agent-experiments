# Questions, and what was decided

1. **The ticket deletes rows, and ADR 0005 said no command does.** The ticket was followed, and
   ADR 0005 now names this one exception. The deletion cannot be undone except from an earlier
   backup.
2. **Does closing with one currency close the others?** Yes. A year is closed as a whole, and its
   undone purchases are cleared in every currency.
3. **What else is closed?** Only what the ticket lists: adding, assigning and splitting
   (`rule-apply` passes over closed years, as it assigns). Returns, gift marks, undo, redo and
   duplicate answers still work. So a purchase can be undone after its year is closed; it is then
   kept, and the summary counts it in `undone`.
4. **Does a receipt belong to the purchase it became?** Yes. The stored text of a receipt that
   waited is deleted with its purchase.
5. **A kept purchase was flagged as a copy of a cleared one.** The flag and its reason are removed.
6. **A receipt is still waiting and its year is closed.** `receipt-retry` lists it in `failed` and
   keeps it with the reason, rather than failing the whole retry every time.
