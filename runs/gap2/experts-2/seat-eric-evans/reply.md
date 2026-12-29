1. **Receipt-level amounts have nowhere to go.** Tax, tips, delivery fees, bag or bottle deposits and order-wide discounts or coupons are normal. There are no negative lines and no purchase-level adjustment, so the total won't match what was paid, or the person must fake the line amounts. Ask what the household calls these and how they are spread across who the items are for.

2. **Nothing can be corrected.** A mistyped amount, date, merchant or currency, or a misread receipt, can only be undone and re-entered, which loses splits, gift marks and returns. A misspelled, duplicate or departed person or project can't be renamed, merged or retired at all.

3. **Who paid is missing.** A household will soon ask "who owes whom", which needs the payer or payment account on each purchase and a way to record settling up, as shared-expense tools do. If this is out of scope, say so, because "for" may be read as "owes".

4. **Matching against the bank or card statement is absent.** People need to know which card or cash paid, what was actually charged (including foreign-currency conversion into home currency), and which purchases are missing. Per-currency totals alone can't say what a trip abroad cost.

5. **Spending can't be viewed by period or kind.** `totals` covers all time, so "what did we spend on Kitchen or on Ana in March" has no answer. There is also no category (groceries, clothes) distinct from person or project, and no budget against it.

6. **"Return" covers only one real event, and only loosely.** Exchanges, store credit, price adjustments, refunds of tax or shipping, and returns of some units of a quantity line are not modelled. A returned gift still counts towards `count` at `"0.00"`, so the business needs to say whether it was still "given".

7. **The duplicate rule will misfire both ways.** Two identical coffees on one day are flagged. The same purchase entered by hand and from a receipt, with "Corner Mkt" or a date off by one, is missed, and the only remedy drops one copy rather than merging its assignments, returns or gift marks into the other.

8. **Rules can go wrong and be hard to repair.** "oil" also matches "toilet paper", the earliest rule beats a more specific later one, and undoing a bad rule leaves its lines assigned with no bulk way to revert them. There is also no preview, no merchant condition and no rule that splits a line.

9. **Return windows, warranties and proof of purchase are why people keep receipts.** Expect requests for return-by and warranty dates, order numbers, notes, and the original receipt file kept with the purchase and included in the backup.

10. **Real receipts are messier than the two layouts.** Weighed goods (0.452 kg), multi-buy discounts, negative lines and subtotal or tax rows would all be refused. A waiting receipt that later fails disappears from the list with no way to see its text, fix it or retry it, and receipts need a route to be reviewed and corrected.

11. **Recovery depends on a new, empty database and a manual backup.** There is no export to a spreadsheet, and nothing says whether a backup from an older version restores into a newer one. A mistaken split, gift mark or assignment also has no undo.

12. **Recurring purchases and gift planning are likely next asks.** Subscriptions and regular bills get retyped every month. Gift-givers want ideas and budgets before buying, and gifts to people outside the household currently force those people into the same `person` list as household members, showing up in `totals`. These are two different concepts sharing one model.