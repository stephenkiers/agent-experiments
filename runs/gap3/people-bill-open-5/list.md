1. **Nothing gets in without work.** The only inputs are typing JSON and two made-up text layouts, so there is no photo, PDF, email receipt or online order history; Hannah, Tessa, Doreen and Jordan would record almost nothing, and Graham would tire of it.

2. **There is no bank or card statement import.** It is the most realistic automatic source, the only way to catch charges nobody knew about (Graham's store account and his son's subscription), and the only way someone with no records, like Tessa, gets any history.

3. **None of the six can use a command line with JSON and ids.** You need to say who builds the app they actually touch, on a phone at the till, and whether this engine gives that app what it needs.

4. **The diner bill cannot be recorded properly: there is nowhere for tax or tip.** They would have to be fake lines, not shared between the two guests in proportion to what each had, and left out of each person's cost.

5. **One purchase can arrive as several pieces of evidence.** The itemised slip says $56.61, the card slip $66.80 and the times are an hour apart, so entering both counts the meal twice and the duplicate check misses it; the pieces need to be matched and attached to one purchase.

6. **Nothing records how or by whom something was paid.** Without card, account and buyer (as distinct from who the item was for), Graham cannot find business purchases on a personal card, spot a family member's charges or cross-check a statement.

7. **The engine assumes the bill is what the user paid.** Jordan sends a share of a family bill, or fronts all the tickets and is paid back, so his totals need who paid, his own share, who owes whom and whether it has been settled.

8. **`totals` has no date range.** "Where did the money go this month" and "what did each child cost this year" are the main questions, and they cannot be answered.

9. **There are no categories.** Person and project cannot also say "eating out", "books", "sports" or "medical", which is exactly what Tessa needed for her insurance claim and what Hannah wants per child.

10. **Nothing notices recurring charges or changes.** Subscriptions, a provider or seniors' home quietly raising its price, a new payee or an unusually large charge are the problems that actually hurt Graham and Doreen.

11. **A purchase cannot be corrected.** A wrong date, amount, merchant or missing line means undoing and re-entering it, which loses splits, gifts, returns and reasons.

12. **The user cannot see what needs checking.** Trust needs a review list of what was read or assigned automatically, the original receipt beside it, a way to confirm it, and a warning when lines do not match the printed or charged total.

13. **The original receipt is not kept.** A photo or file is needed as proof for insurance, tax, warranty, returns and disputes.

14. **There is no shared access.** Doreen's son, Graham's family and Jordan's joint account need separate logins, permissions and a history of who changed what.

15. **Privacy within a household is not considered.** A gift recipient can see their own present, and Jordan's mother or a family member may see more than the owner intends.

16. **Sensitive financial data has no stated protection.** Login, encryption (including backups), automatic backup, complete deletion and what an outside reading service may keep all need decisions.

17. **Nothing can be exported or reported.** Graham needs a spreadsheet, and an insurer, accountant or attorney needs a dated summary such as average monthly eating out with the supporting receipts.

18. **Business and household money are not separated.** Graham needs a business flag, partial business use, sales tax amounts and a list of what the business owes him or he owes it.

19. **There are no budgets.** Tessa wants to know whether she is keeping to one, ideally before the month ends, and Doreen lives on a fixed one.

20. **Real receipts have discounts, coupons, deposits and fees.** Negative amounts are not allowed, so Jordan's staff discount or a whole-bill coupon has nowhere to go and cannot be spread across the lines.

21. **Real receipts are messier than the two readers allow.** The diner slip has guest sections, zero-price items, paid add-ons, a base and tax, a store number in the name and no currency; weighed goods and fuel also have fractional quantities.

22. **Rules are too blunt to trust.** "milk" also matches "milk chocolate", the oldest rule beats a more specific one, rules cannot use merchant, card or amount or produce a split, and `rule-apply` cannot be previewed or reversed in one step.

23. **Whole receipts cannot be assigned or split at once.** "All of this was for Sam", "split the bill evenly" or "Guest 02 is my friend" should be one action, including a household or "all the kids" group.

24. **Duplicate detection fails both ways.** Two identical coffees in a day are flagged, while "MAPLE DINER #0319" and "Maple Diner", or a posting date one day later, slip through, and suspected duplicates count in totals until someone resolves them.

25. **Refunds do not match the return model.** They often cover several items with tax, arrive as store credit or an exchange, belong to a purchase never recorded, or land months later and change a past period's figures.

26. **Much spending has no receipt.** E-transfers, cash, automatic bill payments, fees and money given to grandchildren need a quick way in, and transfers between one's own accounts must not count as spending.

27. **Foreign purchases are charged in the home currency with fees.** The receipt and the statement will not match, and there is no combined total across currencies.

28. **People and projects cannot be renamed, merged or removed.** Typos, duplicates and finished projects stay forever, and friends Jordan splits with sit in the same list as family.

29. **Gift cards, loyalty points and benefits are missing.** Part-payment by gift card, status-based tax exemption, and medical or insurance reimbursements all change what something really cost.

30. **Return windows, warranties and subscription renewal dates are not tracked.** Other tools commonly remind people before money is lost.

31. **Siegfried's need is a different product.** Net worth takes accounts, investments, property and debts, so say plainly that it is out of scope or plan for it.

32. **Waiting and failed receipts can get lost.** Retry is manual, a waiting receipt cannot be viewed or discarded, a failed one gives no reason and leaves nothing to fix, and one also typed in while waiting gets added twice.

33. **The currency change can conflict with stored data.** An existing `"12.50"` JPY amount cannot both keep its value and print with no decimals, so someone must decide what happens to it.
