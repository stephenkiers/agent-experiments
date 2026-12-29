1. **Getting data in without typing.** Most of the six will never enter purchases, and two text layouts don't cover what they actually have: bank and card statements (CSV/OFX), photos, PDFs and emailed receipts. Without import, the tool mostly stays empty, and even Graham sees only the purchases someone fed it.

2. **Which card or account paid, and who bought it.** Nothing records this, so Graham can't find business spending on a personal card, spot family members' charges on a shared store account, or match a purchase to a statement.

3. **Spotting charges nobody noticed.** Recurring subscriptions, a long-standing provider quietly raising its price, a new spender or an unusually large charge are what hurt Graham and Doreen. The engine only records and never draws attention to anything.

4. **Totals for a period.** `totals` covers all time, so nobody can ask what each child cost this year, what Tessa spent this month, or what changed since last month.

5. **What kind of spending it was.** People and projects don't say "eating out", "medical" or "books". Tessa's insurance claim, and any "where does the money go" view, needs categories and a breakdown by merchant.

6. **One purchase seen twice from different sources.** A receipt and a card charge for the same purchase need to be matched, not counted twice, even when the merchant name or date differs slightly or a tip changed the total.

7. **Correcting a purchase.** A wrong amount, date, merchant or currency, perhaps from a reader, can only be undone and re-entered, losing its splits, gifts and returns. Lines can't be added or removed either.

8. **Tax, tips, discounts and fees.** Real receipts have sales tax, deposits, coupons, Jordan's staff discount and tax exemptions, and neither reader nor purchase has a place for them. Decide whether they are spread across lines, so each person's cost is what was really paid.

9. **Who paid versus whose share it was.** Jordan fronts tickets and gets paid back, or e-transfers his share of a bill someone else paid. Without this, his spending is overstated in one case and doesn't match his bank in the other.

10. **Access for more than one person.** Doreen's son needs to see what she sees, and households share. Settle who may see and change what, including how a gift stays hidden from a recipient who has access.

11. **Being able to check what was done.** Manual changes such as reassigning, splitting and gift marking leave no history and can't be undone, and nothing says who made them. People need that, plus the original receipt, before they trust automatic results.

12. **False duplicates and mistaken removal.** Two identical coffees on one day are normal, yet `keep:false` removes a purchase with no stated way back. It is also unclear what happens to `duplicate_of` when the original is undone.

13. **Assigning in bulk, and smarter rules.** Hannah won't go line by line, so she needs to assign a whole purchase, store or card at once, including to "the whole family". Description-substring rules can't use merchant or card, can't split, and "tea" also matches "steak".

14. **Getting evidence out.** An insurer, accountant or family member needs a readable report or spreadsheet export for a chosen period and category, with receipts attached. A backup file doesn't do that.

15. **Refunds that don't fit a line.** Whole-order refunds, restocking fees, price adjustments, store credit and disputed or fraudulent charges are common. A statement refund may also arrive with no obvious purchase to attach it to.

16. **Budgets and fixed income.** Tessa and Doreen need to know whether they are on track and what is still due this month, which requires budgets, regular bills and probably income.

17. **Receipts that are read wrong or twice.** `plain` has no total, so a missing line goes unnoticed. A failed waiting receipt has no stated way to be seen, fixed or recovered.

18. **Changing people and projects.** They can't be renamed, merged or retired, so typos, duplicate entries and people who leave the household stay forever.

19. **More than one currency.** Trips and foreign online orders are billed to the card at a converted amount with fees. Nothing links that to the receipt or gives one combined total.

20. **Scope for net worth.** Siegfried wants accounts and investments in one place, which this purchase recorder doesn't address. Confirm that it is deliberately out of scope.
