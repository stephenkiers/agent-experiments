# Questions and decisions (T3: returns and duplicates)

Nobody could be asked during this work, so these are the calls made where the ticket left
something open. Each can be changed.

1. **Shares on a return.** The ticket says a return on a line with shares comes off the shares
   in proportion, rounding down and handing leftover cents out in order. Today a line has at most
   one owner (one share, the whole line amount), so the whole return comes off that owner. The
   rounding rule is not coded because no line can have two shares yet. If multi-owner lines are
   added, that rule must be implemented in `totals`.

2. **Duplicate total.** A duplicate is judged on the purchase's total as entered (before returns),
   because the ticket says a purchase's `total` stays as it was.

3. **Removing a purchase.** `duplicate-resolve` with `keep:false` deletes the purchase, its lines
   and their returns from the database. A removed purchase is always an open case, and an open
   case always has an earlier copy, so no later purchase can point at a removed one. No
   `duplicate_of` needs re-pointing on removal.

4. **Return date.** The return's `date` is checked to be a real calendar date only. It is not
   checked against the purchase date, and returns are not limited to dates after the purchase.

5. **Returns and reassignment.** A return stays with its line. If `line-assign` moves the line,
   the return comes off the new owner in `totals`.

6. **Migration of existing databases.** `migrate` adds the `duplicate_of` column to `purchases`
   with `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`, so a database made by T1 gets it on the next
   `migrate`. Existing purchases are not checked for duplicates retroactively; they keep `null`.
