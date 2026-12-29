1. **Fixing a typed or misread purchase:** Nothing can edit a merchant, date, amount, line or currency, so one typo means undoing and retyping, which loses splits, gift marks and returns. A user who scanned a receipt with one wrong line needs an edit that keeps everything else.

2. **Receipt totals that don't match the items:** Real receipts have tax, tips, delivery fees, discounts, coupons and bottle deposits, but lines can't be negative and there's no way to spread a charge or discount across lines. Either the total won't match the bank statement or people invent fake "Tax" lines that skew per-person totals.

3. **Who paid, and settling up:** The tool records who an item is *for*, not who paid or by what card or account. A household will quickly ask "who owes whom?" and "which card was this on?", as Splitwise-style tools answer.

4. **Totals and reports by period:** `totals` covers all time only, so "what did we spend on Ben in March, or on the kitchen this year?" can't be answered. Categories such as groceries or utilities are also missing, and budgets depend on them.

5. **Finding and reviewing unsorted or wrongly assigned lines:** There's no worklist of unassigned lines, and no preview of what `rule-apply` or a new rule would change. A broad rule like "milk" silently catches "milk chocolate", and undoing the rule leaves those lines assigned with no bulk way to revert them.

6. **Managing people, projects and rules:** A misspelled or duplicate name can't be renamed, merged, archived or removed, and a finished project stays in every list forever. Two people named "Ana" are also allowed without warning.

7. **Returns after real life happens:** A return can exceed what is sensible per item (there's no returned quantity), store credit and exchanges aren't covered, and a refund in a later month changes past totals with no date-based view. Re-splitting a line after a return also silently moves the refund between people.

8. **Duplicate detection misses and false alarms:** Two identical coffees on the same day get flagged, while the same receipt entered by hand and by reader ("Corner Mkt" vs "Corner Market", or a slightly different total) slips through. Users need to see both purchases side by side, and removing one as a mistake should be reversible, since `keep:false` appears to be permanent and outside `undo`.

9. **Gifts are a secret in a shared household:** Anyone running `purchase-list`, `search` or `gift-year` sees what they are getting. Gifts also can't be given to someone outside the household without adding them as a "person", which then clutters `totals`.

10. **Waiting and failed receipts can get lost:** A waiting receipt can't be viewed, cancelled or entered by hand, and retrying the same file twice while the reader is down queues it twice. A failed one is dropped with only an ID, so the user can't tell which paper receipt to re-enter or why it failed.

11. **Backup and restore safety:** `backup` silently overwrites any file at the given path, and restore only works on an empty database, with no check or preview of what a backup contains. Households also need a readable export (CSV) for spreadsheets or taxes, and a reminder or routine so backups actually happen.

12. **Using it day to day:** Typing JSON with opaque IDs, with error messages of "any words", is unworkable for a household. Users need names accepted in place of IDs, errors that say which field or line is wrong and how to fix it, and results that echo names rather than just IDs.