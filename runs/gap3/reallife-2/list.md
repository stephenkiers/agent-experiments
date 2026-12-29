1. Real receipts have tax, tips, discounts, coupons, bottle deposits, delivery fees and cash rounding, so the item lines often don't add up to what was paid. How should these be entered (negative lines?), and how should they be shared among people and projects?
2. There is no way to correct a typo in an amount, date, merchant, currency or description, or to add a missed line. Undoing and re-entering loses the splits, gifts and returns already attached.
3. Nothing records who paid, how they paid, or whether anyone has paid them back. A household will likely want to know who owes whom and to settle up.
4. Amounts already stored in JPY or KRW may have fractions (and KWD or BHD amounts may have been typed expecting two decimals), yet T9 says they keep their value and print with the new decimals. What should happen to a stored `"1200.50"` yen, including in returns, splits and old backups?
5. `totals` covers all time, but people ask what they spent this month or year, per person and project. Should a return count in the period of the purchase or of the refund?
6. Most households want categories (groceries, utilities, clothes) and budgets with a warning when one is nearly spent. "Person or project" answers who an item was for, not what kind of spending it was.
7. People have paper, photos, PDFs and e-mailed receipts, not tidy text files. Do they expect photo reading, and should the original be kept as proof for returns, warranties or taxes?
8. If household members can see the tool, gift lists and gift-marked purchases spoil surprises. Should gifts be hidden from their recipient, which would also mean knowing who is using it?
9. Removing a duplicate appears permanent, and it can take hand-made splits, returns or gift marks with it. It should be reversible, and it needs a rule for what happens to copies when the original is removed or undone.
10. A waiting receipt that can't be understood on retry stops waiting, and its stored text may then be the only copy. It should be kept for correction, and people need a way to view or cancel waiting receipts and to avoid queueing the same one twice.
11. Duplicate detection misses the same purchase entered with a different date or merchant spelling ("Corner Mkt"), and flags two genuine identical coffees. Should it compare items, allow near matches, or catch the same receipt file read twice?
12. People and projects can't be renamed, removed, finished or merged, and two can have the same name. A finished kitchen or a departed housemate would stay in every list.
13. Rules match any part of a description, so "oil" also catches "toilet paper", and they can't be edited, reordered, previewed, limited to a shop or made to split. A bad `rule-apply` can't be reversed in one step.
14. Assigning, splitting, gift marking and duplicate decisions can't be undone, and there is no history of who changed what. In a shared household, one person can silently overwrite another's work.
15. Money paid abroad is charged to the card in the home currency, with a fee. Totals by separate currency can't say what the household really spent without the charged amount or an exchange rate.
16. Rent, utilities and subscriptions recur and often have no receipt. Should the engine create them on a schedule and point out when a price changes?
17. Return windows and warranty expiry dates are a common reason to keep receipts. Would reminders for these be useful?
18. Refunds don't always fit "money off one line": whole-receipt returns, exchanges, store credit, restocking fees, or returning one of three items. Which of these need to be recorded?
19. People will want to get data out to a spreadsheet or for taxes, and to check it against or import from bank statements. A backup only the engine can read does neither.
20. How will the household actually use this? Typing JSON with internal ids is unworkable at a shop counter, so they may need a phone or web screen, shared access, and automatic backups kept somewhere else.
