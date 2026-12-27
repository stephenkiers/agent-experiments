# Questions and decisions (T3: returns and duplicates)

Nobody answered these during the work. Each one is the decision taken; change it if it is wrong.

1. **Removing a mistaken duplicate deletes it.** `duplicate-resolve` with `keep: false` deletes the
   purchase, its lines and their returns. Only a copy (an open case) can be removed, and a copy is
   never the earliest purchase, so no `duplicate_of` points at a removed row. If you want an audit
   trail, a soft-delete flag would be the change.

2. **Proportional split of returns on shared lines.** The engine gives each line at most one owner
   (a person or a project), so every line has one share, and the whole return comes off that owner.
   The multi-share rule (round down per share, leftover cents in order) is not implemented because no
   command can make a line with several shares yet. Add it when lines can have several owners.

3. **Merchant comparison.** Merchants match when they are equal after trimming whitespace at both ends
   (JavaScript `trim`) and lowercasing (JavaScript `toLowerCase`). Spaces inside the name still count.

4. **Duplicate check uses the purchase total before returns**, as the ticket says: purchases are
   compared by the sum of their line amounts, not by what is left after returns.

5. **Existing databases.** `migrate` adds the `duplicate_of` column with `ADD COLUMN IF NOT EXISTS` and
   creates the `returns` table, so a database set up by the previous ticket is upgraded in place.
   Existing purchases get `duplicate_of = null` and are not checked for duplicates retroactively.

6. **Test isolation.** The CLI test counted all purchases, which broke once another test file added
   purchases in parallel. It now counts only its own currency.
