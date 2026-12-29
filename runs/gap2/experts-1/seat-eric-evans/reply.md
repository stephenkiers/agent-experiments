1. **A receipt-level total is often not the sum of its lines.** Sales tax, tips, service charges, delivery fees, bottle deposits, rounding, and discounts or coupons (which would be negative lines) can't be recorded or shared out fairly. The household's totals then won't match the bank statement, and real receipts may be rejected.

2. **Who paid is missing.** A household will want to know who paid, how (cash, which card) and who owes whom, including reimbursements and settling up, as tools like Splitwise do. "For a person" currently says who consumed, not who bears the cost.

3. **A purchase can't be corrected.** A wrong date, merchant, amount or missed line can only be fixed by undo and re-entry. That loses splits, gift marks, returns and ids, so we need to decide what "correcting a purchase" means, as distinct from undoing it.

4. **What do gifts, undo and duplicate removal do to the things that depend on them?** A fully returned gift still counts as a gift of 0.00, and an undone or removed purchase may still have returns that can be added, undone or redone against it. Redoing a return could also exceed the line amount if another was added meanwhile. State these invariants for the Purchase as a whole.

5. **The words "removed", "undone" and "returned" need one agreed meaning each.** Removing a duplicate appears permanent while undo is reversible, so a mistaken `keep:false` loses a real purchase. An undone original also leaves its copy's `duplicate_of` pointing at something that no longer counts.

6. **Duplicate detection will be wrong in both directions.** Two identical coffees on one day are flagged, while the same receipt typed by hand with a slightly different merchant name ("Corner Mkt") or a card-statement date is missed. Merchant probably deserves to be a concept of its own, with aliases, which rules and search would also use.

7. **Categories and budgets are absent.** "How much did we spend on groceries this month, and are we over?" is likely the first question a household asks, and "project" shouldn't be stretched to answer it. We also need totals by date range, since `totals` only covers all time.

8. **People, projects and rules change over time.** There is no way to rename, merge or retire them, such as a finished kitchen project, a child who moved out, "Ana" entered twice, or a wrong rule's past assignments. Retiring must keep history intact.

9. **Is "Ana the gift recipient" the same concept as "Ana the household member"?** Gifts to grandparents and friends will add them to every `totals` people list. Surprise gifts are also visible to the recipient in a shared household.

10. **Money across currencies and from the bank.** A trip abroad is paid in the home currency at some exchange rate with fees, and nothing links the two. People will also expect to import a bank or card statement and match it against receipts to find what was never entered.

11. **What happens after the purchase matters too.** People keep the receipt image or original text to prove a return or warranty, note return deadlines, and want refunds that aren't tied to one line (whole-order or goodwill credit, store credit, price adjustment).

12. **Recurring costs and getting data out.** Rent, subscriptions and utilities shouldn't be retyped monthly. A readable CSV export (for tax time or a spreadsheet) is a different need from an engine-only backup.