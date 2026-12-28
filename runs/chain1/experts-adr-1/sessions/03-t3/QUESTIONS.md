# Questions, and what was decided

1. **Should purchases stored before this ticket be checked for duplicates?** Yes, once, when
   `migrate` first applies this change. They then appear in `duplicate-list`.
2. **What happens to a removed purchase and its lines in other commands?** They are treated as not
   there: `purchase-get`, `line-assign` and `return-add` give `not_found`. `duplicate-resolve` on it
   gives `conflict`, since the id is known and the case is closed. Its rows are kept in the database
   (ADR 0005), including its returns.
3. **What if the leftover cents would take a share below zero?** (Possible only once a line has
   several shares.) The share gives what it has left, the rest passes to the shares in order, and
   anything no share can give comes off unassigned.
4. **What happens to earlier returns when a line is reassigned?** They are placed again on the new
   shares, so money returned follows what the line is now for.
5. **Which white space and case rules apply to merchants?** All white space at either end is
   ignored, not only spaces. Case is compared by upper-casing then lower-casing, so "Straße" matches
   "STRASSE". Accents and inner spacing still count.
6. **May a return be dated before its purchase, or in the future?** Yes, any real date.
7. **Does an unresolved duplicate count in totals?** Yes, until it is removed.
