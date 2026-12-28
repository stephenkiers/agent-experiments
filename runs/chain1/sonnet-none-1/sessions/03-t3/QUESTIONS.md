# Open questions, and what was decided

1. **Purchases stored before this change that are already copies of each other: are they cases?**
   Yes. `migrate` marks them by the same rule, so they appear in `duplicate-list`.
2. **Does a removed purchase's data need to be kept?** No. `keep: false` deletes it, with its
   lines, shares and returns. This cannot be undone.
3. **What does a command say about a removed purchase or its lines?** `not_found`, including
   `duplicate-resolve` on it a second time.
4. **What counts as "spaces at either end" of a merchant?** Any white space, tabs included.
   Accented letters written in two different Unicode forms still count as different.
5. **Several returns on a line with several shares: divided one by one, or as their sum?** One by
   one, in the order added. So that no share goes below zero, a share that has nothing left is
   passed over, and the rest goes to the next. (No command makes more than one share yet.)
6. **May a return be dated before its purchase?** Yes; the ticket sets no rule for the date.
7. **Does a return change what counts as a duplicate?** No. The total compared is the purchase's
   `total`, which returns leave as it was.
