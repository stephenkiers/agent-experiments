1. **A receipt is more than its items.** Tax, tips, discounts, coupons, delivery fees and bottle deposits have no place in the model, so totals won't match the bank statement and real receipts may be unreadable or wrong. Decide what the business calls these, whether negative lines exist, and how they are shared among the people on the other lines.

2. **Nothing can be corrected.** A mistyped date, price or merchant means undoing and re-entering the purchase, which loses its splits, gift marks, returns and reasons; `undo` also doesn't cover a wrong split, assignment or gift mark. People need to amend a purchase while it keeps its identity.

3. **Who paid is missing.** A household that splits lines will soon ask "who owes whom?", which needs a payer (and perhaps card or cash) and a record of settling up. Ask whether "for" means who consumed it or who bears the cost.

4. **There is no spending over time or by kind.** `totals` covers all history, and there are no categories such as groceries or utilities (a project is not one), so "what did we spend on food in March?" has no answer. Budgets and monthly reports are the core of comparable tools, and they need a rule for whether a return counts in the month of the purchase or of the refund.

5. **Older yen and dinar data may break the new money rule.** A stored `"1200.50"` JPY cannot both "keep its value" and print with no decimals. Ask what happens to such purchases, their shares and returns, and to old backups.

6. **"Duplicate", "removed" and "undone" are not yet one clear model.** What happens to an open case, or a `duplicate_of`, when the original is undone or later redone? A mistaken `keep:false` also seems to be permanent, unlike every other removal.

7. **The duplicate check misses the likely cases and flags innocent ones.** A hand entry and a receipt that spell the shop differently, or differ by a day, slip through, while two identical coffee runs are flagged. Merchant may need to be a concept of its own, with aliases.

8. **A bad rule is hard to clean up.** "milk" also catches "milk chocolate", receipts abbreviate descriptions, and undoing a rule leaves all its assignments in place. People will want to preview a rule, limit it by merchant, reverse what it did, and have it split a line (rent or internet shared 50/50).

9. **Returns don't follow what really happened.** If Ana returns their one of two split items, the refund still comes off everyone in proportion. Returns also can't say how many units came back, and exchanges and store credit aren't covered.

10. **People and projects can never be renamed, merged or retired.** Typos, two people with the same name, finished projects and someone moving out will all happen. A gift recipient such as Grandma must also become a "person" who shows up in household totals, which suggests household member and recipient are different concepts.

11. **Gifts are visible to the people they are meant to surprise.** In a shared household tool, `purchase-list`, search and `gift-year` reveal everything. Ask whether that matters, and also whether gift ideas or a budget per recipient are wanted.

12. **Foreign purchases have no home-currency value.** A trip paid by card is charged in the household's own currency, but the model can't record that charged amount or rate. Spending, settling up and gift years therefore stay fragmented by currency.