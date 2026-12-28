# Questions and decisions taken without an answer

These came up while building TICKET.md (returns and duplicates). Each has what was decided, so
it can be changed.

1. **"Earliest" purchase for a copy.** Taken as the first added (order added), not the earliest
   date. Changing it means changing `findEarliestCopy` in both stores.
2. **Return dates.** `date` is required and must be a real date. Nothing checks it against the
   purchase date or stops a future date.
3. **Removed purchases.** After `duplicate-resolve` keep=false, `purchase-get`, `return-add` and
   `line-assign` on that purchase's lines report `not_found`, as the ticket says it is gone. A
   second resolve on it is `conflict`.
4. **Race on returns.** The "not more than the line amount" check reads, then inserts. Two
   `return-add` runs at the same moment could both pass. The fix is a row lock on the line
   (`SELECT ... FOR UPDATE`) inside a transaction; not done.
5. **Race on copy check.** Two `purchase-add` runs at the same moment can miss each other as
   copies. Not locked; same kind of fix as 4.
6. **Merchant comparison.** Lower-casing is done in JavaScript (`toLowerCase`) for the new purchase
   and in Postgres (`lower` plus a whitespace regex) for stored ones. They agree for ordinary
   text; unusual non-ASCII case or whitespace may differ.
7. **Several shares on one line.** The ticket's rounding rule (floor each part, leftover cents
   in order) is not implemented, because a line has at most one share (ADR 0011). The code and
   ADR 0014 say so; the rule needs building when a line can have several owners.
8. **Reason for removal.** A removal stores a fixed reason ("duplicate-resolve: a mistake"); the
   command has no field for a reason. Add one if wanted.
9. **Pointer to a removed copy.** If an open case points at an earlier purchase that is later
   removed, `duplicate_of` still names it. Kept as the record of what was matched.
