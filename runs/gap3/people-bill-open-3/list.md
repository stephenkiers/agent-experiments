1. **Nothing gets in by itself.** Apart from two made-up text layouts, everything is typed, and five of the six (and probably Graham, over time) will stop. It needs bank and card statement import, and receipts from photos, email or store accounts, which the "never read a photo" rule currently shuts out.
2. **No record of who paid, or with which card or account.** Graham can't find business purchases on personal cards, spot a family member charging a shared store account, or see what the business owes him.
3. **Nothing checks records against what was actually charged.** Without matching receipts to statement lines, unnoticed charges, forgotten subscriptions, missing receipts and wrong amounts stay invisible.
4. **Tax, tip and fees have no place.** The diner's lines add to 53.64, but 66.80 left the account, so the person must either lose 13.16 or invent lines and divide tax and tip between the guests by hand.
5. **One purchase often arrives as two or three records.** The itemised bill, the card slip and the statement line need to be joined into one; entered separately they count twice, and the duplicate check misses it because the totals differ.
6. **Paying for others and being paid back isn't modelled.** When Jordan buys all the tickets, the whole amount looks like their spending, with no record of who owes what or which repayments have arrived.
7. **Paying only a share of someone else's bill isn't modelled either.** Jordan's e-transfer to family needs to count as just that share, with the full receipt attached if wanted, and without counting the rest as theirs.
8. **There are no categories.** "Eating out", groceries, medical and sports can't be totalled, which is the main thing Tessa, Hannah and Graham want to know; a person or project isn't a substitute.
9. **Totals can't be limited to a period or compared over time.** `totals` covers all time only, so there's no "this month", "last year" or "what I normally spend".
10. **Recurring charges and price rises aren't noticed.** A forgotten subscription, or a provider quietly charging Doreen more, should be flagged without anyone having to look.
11. **The engine never tells anyone anything.** New payees, unusually large charges, a pressured sale or an unfamiliar family member's spending need an alert or a short periodic summary.
12. **There are no budgets.** Tessa wants to know whether they're keeping to one, and ideally to be warned before going over.
13. **There is no usable interface.** JSON commands in a terminal rule out nearly all six, who need a phone app or something that needs no action at all.
14. **There is one view and no users.** Doreen's son, Jordan's mother and Graham's family need their own access, with limits on what they can see and change, and a record of who did what.
15. **Saved purchases can't be edited.** A wrong date, merchant, price or missing line means undoing and re-entering, losing splits, gifts and returns along the way.
16. **Much of what people do can't be undone.** Assignments, splits, gift marks and `rule-apply` have no undo, and `duplicate-resolve` with `keep:false` removes a purchase with no stated way back.
17. **Automatic work can't easily be reviewed.** People need to see what was read, assigned or rejected since they last looked and confirm or correct it, including low-confidence reads, or they won't trust it.
18. **The original receipt isn't kept.** To cross-check, prove a claim to an insurer or return an item, people need the image or text attached to the purchase.
19. **There is nothing to hand to anyone.** Insurers, accountants and family need a report or spreadsheet export with dates, categories and supporting receipts.
20. **Real receipts won't fit the two readers.** The diner slip has guest sections, zero-priced items, unpriced modifiers, priced add-ons, subtotals and "Sun Nov 15, 2026"; a failed read should keep the receipt and ask for help, not just reject it.
21. **Discounts and other negative lines can't be entered.** Coupons, Jordan's staff discount, bundle savings, deposit refunds and cash rounding all occur on receipts, and the value of a discount or benefit can't be tracked.
22. **Spending with no receipt has no natural home.** Rent, the seniors' home, e-transfers, bank fees, automatic payments and cash need quick entry or automatic capture.
23. **Refunds don't always match a line.** A refund may include tax, cover a whole order, deduct a restocking fee, arrive as store credit or come weeks later on a statement with no item named.
24. **Gift cards and stored balances will count twice or vanish.** Loading a card and then spending from it, or paying partly with points or store credit, needs different treatment from ordinary spending.
25. **Reimbursements from insurers, benefits or an employer don't reduce cost.** Medical, flood and business expenses need "claimed", "paid back" and "still owed", and Jordan's status benefits may change the tax charged.
26. **Business and tax use needs more than a project.** Graham needs business, personal and deductible flags, the tax amount on each purchase, and a list of items that were put on the wrong card.
27. **Assigning is still line by line.** It needs a whole-purchase assign or split, a default owner, a "whole household" group and the option to leave detail out, or Hannah won't do it.
28. **Text-fragment rules are too blunt.** "tea" matches "steak", and receipt descriptions are often cryptic codes; rules should also use merchant, card and category, be able to split, and learn from corrections.
29. **Duplicate detection is wrong in both directions.** Two identical coffees in a day get flagged, while "MAPLE DINER #0319" and "MAPLE DINER 319", or a date off by one, slip through.
30. **The same merchant and item go by many names.** Without merging them, search, suggestions and "how much at this shop" give partial answers that look complete.
31. **People and projects can't be renamed, merged, retired or deleted.** Typos, duplicates, friends from one dinner and finished projects will pile up in every total.
32. **Foreign purchases have two amounts.** The receipt is in one currency and the card is charged in another, with a fee; nothing links them or gives a combined total.
33. **T9 contradicts itself for old data.** An amount such as `"10.50"` already stored in JPY can't both keep its value and print with no decimals, and three-decimal currencies other than KWD and BHD (such as OMR), and other zero-decimal ones, are wrongly treated as two.
34. **Privacy and security aren't addressed.** Financial, medical and family data sits with no access control or encrypted backup, and shared views could reveal gifts to their recipients.
35. **Backup depends on someone remembering.** It needs to run automatically and be kept off the machine, and a restore can't merge with anything already entered.
36. **Waiting and failed receipts are a dead end.** A waiting receipt can't be cancelled, the same one can be queued twice, nothing retries automatically, and one that fails on retry can't be inspected or recovered.
37. **Return windows and warranties aren't tracked.** Other tools keep these dates with the receipt and remind people before they expire.
38. **Net worth is out of scope.** Siegfried's main wish needs accounts, investments and balances, so the person should say plainly whether this tool will ever serve them.
