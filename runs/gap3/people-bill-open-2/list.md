1. **Nothing gets in without work.** Only typed JSON and two made-up text layouts are accepted, so five of the six would never record anything, and even Graham would fall behind. Photos, PDFs, emailed e-receipts, store-account order histories and phone share-to-app need to be on the roadmap.

2. **There is no bank or card statement import.** It is the only near-automatic source, and the only way to catch what nobody has a receipt for: subscriptions, shared-account charges, fees, e-transfers and the seniors' home payment.

3. **What was paid is not the same as what was bought.** The diner's itemised slip says 56.61 and the card was charged 66.80, and there is no way to hold both slips as one purchase or check one against the other.

4. **Tax, tip, fees and deposits have no place.** They must either be fake lines, which pollute search and rules, or be left out, and they need to be shared across people in proportion to what each one had.

5. **Discounts cannot be entered.** Amounts have no sign, so coupons, Jordan's staff discount, multi-buy savings, tax exemptions and bottle credits cannot be recorded as printed.

6. **There is no record of who paid or with which card or account.** Graham cannot find business expenses on a personal card, spot family members' charges on the shared account, or match a purchase to a statement.

7. **There are no categories.** "Eating out", "groceries", "medical" or "sports" is the main question for Graham, Tessa and Hannah, and people and projects cannot answer it without being misused.

8. **`totals` has no date range or breakdown.** Nobody can ask what was spent last month, per child this year, or on average at restaurants, which is exactly what Tessa needed for the insurer.

9. **No purchase or line can be corrected.** A misread amount, date or merchant means undoing and retyping, which loses line ids, returns, gifts and assignments.

10. **Automatic results cannot be reviewed or trusted.** There is no "needs checking" state, no check of lines against the printed total for `plain` or typed entries, and no original receipt kept to compare with.

11. **Money owed between people is missing.** Jordan buys all the tickets and is paid back, or sends family his share by e-transfer, so his real spending and who still owes what are both wrong.

12. **Recurring payments and subscriptions are not recognised.** The unnoticed subscription for Graham's son, and anything like it, stays invisible unless the tool lists repeating charges and when they started.

13. **Nothing warns anyone.** A price creeping up, a new payee, an unusually large charge or a sudden run of charges should be raised unprompted, especially for Doreen and Graham.

14. **There are no users, logins or permissions.** Doreen's son cannot see what she sees in a safe way, spouses cannot both contribute, and anyone with the database sees everyone's medical spending and gifts.

15. **A command line with ids is unusable for all six as people.** The request should say what will sit on top of it (phone app, web page or assistant), because capture and review depend on that.

16. **There are no budgets.** Tessa wants to know whether she is keeping to one, and Hannah and Doreen live on one.

17. **Person and project exclude each other.** A child's hockey fees cannot be both "for Sam" and "Hockey", and nothing can be marked business or household while also being for someone.

18. **Nothing can be assigned to a whole purchase or a group.** "All four children", "the household" or "Guest 02's items" must be split line by line.

19. **Rules are too weak to remove the typing.** They cannot use merchant or card, split between people, be edited or reordered, and plain substring matching makes "tea" match "steak".

20. **Real receipts name things badly.** Abbreviations, item codes, modifiers, "N/C" and 0.00 lines, add-ons under a parent item and guest headings need a defined treatment, or search and rules will fail.

21. **Duplicate detection misses the likely cases.** The same visit from two slips, a receipt and a statement line, "MAPLE DINER #0319" against "MAPLE DINER 319", or a posting date a day later will all count twice.

22. **It also flags real repeats and can destroy data.** Two identical coffees in a day look like a mistake, and `keep:false` has no stated way back, unlike `undo`.

23. **Refunds do not all fit returns.** Refunds of tax or tip, price adjustments, cancelled subscriptions, chargebacks, store credit, and refunds with no original purchase recorded have nowhere to go.

24. **Returns change past periods.** A December purchase refunded in February rewrites last year's totals and no longer matches the statement; decide whether money counts when bought or when returned.

25. **Money coming back from others is not a return.** Insurance, benefit plans, First Nations status benefits and business reimbursements need recording, so the true out-of-pocket cost is visible.

26. **There is no export or report.** An insurer, accountant, power-of-attorney review or comparison spreadsheet needs a dated CSV or PDF with supporting receipts.

27. **Existing history cannot be brought in.** Graham's spreadsheet needs a bulk import, and he is unlikely to switch without one.

28. **Search cannot find a purchase the way people remember it.** It cannot search by amount paid, by card, or by a merchant's alternate names, and it returns whole purchases without pointing to the matching line.

29. **Business use needs more than a label.** Graham needs the sales tax on each purchase, the receipt as proof, and a list of business items paid personally that the business owes him for.

30. **Foreign purchases never add up together.** A card charges home currency and an exchange fee, but totals are per currency and the converted amount cannot be recorded.

31. **Gift cards, points, cash and part payments are missing.** Buying a gift card and then spending it can count the same money twice.

32. **Gifts can spoil surprises and leave people out.** A family member with access sees their own present, and gifts to people outside the household require adding them as people who then appear in every `totals`.

33. **People, projects, rules and marks cannot all be maintained.** There is no rename, merge or retire for a person or project, so a typo or a finished project stays forever.

34. **There is no history of who changed what.** Where a son acts for Doreen, or two spouses edit, trust needs to show who entered, reassigned or removed each thing, and when.

35. **Backups are manual, plain files.** Nothing happens automatically, the file holds sensitive data unencrypted, and it cannot be merged into a database already in use.

36. **Dates and times on slips disagree.** The two diner slips are an hour apart, and with no time or payment reference kept, matching slips and telling repeat visits apart is guesswork.

37. **Warranties and return deadlines are not tracked.** Other tools keep these with the receipt, and it is a common reason to look one purchase up again.

38. **Net worth, income and investments are absent.** This is Siegfried's main wish; I would state plainly that it is out of scope rather than leave it unsaid.
