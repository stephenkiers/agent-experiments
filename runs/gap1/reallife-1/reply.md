1. **Editing mistakes.** There is no way to correct a purchase's merchant, date, currency or a line's amount or description, for instance after a bad receipt read. Undo and retype gives new ids and loses splits, gifts and returns.

2. **Who paid, and settling up.** A household needs to know who paid each purchase (and by which card or cash) to work out who owes whom, as Splitwise does. The tickets record only who an item was for.

3. **Totals by period and category.** `totals` covers all time, and there are no categories or budgets. "What did we spend on groceries in March?" has no answer.

4. **Discounts, tax, tips and deposits.** Real receipts have coupons, negative lines, tax added on top, service charges and bottle deposits, but amounts can't be negative and nothing spreads these over lines. Such receipts can't be entered truthfully or will be rejected.

5. **Getting receipts in.** People have photos, PDFs and bank statements, not text in these two layouts. Decide whether photo reading or bank/CSV import is wanted, and whether unread receipts and originals should be kept for warranty or returns.

6. **Duplicate detection is both too strict and too loose.** The same receipt entered with a slightly different merchant name or date slips through, while two identical coffees on one day get flagged. Bank-style matching, or comparing lines, may be needed.

7. **Returns in practice.** Stores give refunds without an identifiable line, refund whole receipts, give store credit, exchange items, or refund a different amount (restocking fee, exchange rate). Also decide what `min_total`, search and duplicate checks should use: the total before or after returns.

8. **Foreign currency.** A holiday purchase is paid from a home-currency account at some rate, but each currency is a separate silo. Decide whether to record the converted amount and fees so there can be one household total.

9. **Changing people and projects.** They can't be renamed, merged, archived or removed, so a typo or a finished project stays forever, and two "Ana"s can be created. Someone moving out needs handling too.

10. **Managing rules.** Rules can't be edited or reordered, can only assign a whole line to one target, and match substrings ("tea" fits "steak"). Matching by merchant, default splits and a way to reapply a corrected rule to earlier lines will be wanted.

11. **Undo gaps.** Assignments, splits, gift marks and duplicate removals can't be undone, and `keep:false` seems permanent. Also define what happens when you act on an undone purchase, or undo one that others are marked as duplicates of or that has returns.

12. **Splits meeting returns and edits.** A return of one unit from a line split by quantity is spread across everyone, even if it was one person's item. Repeated small returns can also round differently from one combined return.

13. **Gifts.** People will want gift ideas and planned purchases, recipients outside the household, several givers or recipients per gift, and gifts received. Someone may also see their own surprise in the list.

14. **Recurring costs.** Rent, subscriptions and utilities shouldn't need typing each month, and they are likely to trip duplicate or forgotten-entry problems.

15. **Several users at once.** Two people may add, retry or return at the same moment, so limits such as "returns never exceed the line" and "one purchase per waiting receipt" must hold under concurrency. There is also no record of who entered or changed anything.

16. **Privacy and access.** Anyone with the database sees everything, including surprise gifts and personal spending. Backup files are plain copies of the same data.

17. **Backups that actually protect.** Backups are manual, overwrite the previous file in place and restore only into an empty database. Ask for safe writing, scheduled or dated copies, and restoring a backup made by an older version.

18. **Existing data when decimals change.** Old JPY or KWD amounts were stored with two decimals, so a value such as `"12.50"` JPY has no valid form under T9, and splits of JPY could hold fractions of a yen. "Keep their value" needs a rule for these.

19. **Export and reports.** There is no CSV or spreadsheet export for tax time, accountants, insurance claims or moving to another tool.

20. **Warranties and return deadlines.** Households often want to find the receipt for a broken appliance and be reminded before a return window closes.