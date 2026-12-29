1. **Tax, tips, delivery fees, deposits and rounding:** real receipts carry charges that are not items, and since `total` is only the sum of lines, it often won't match what was paid. Should these be their own lines or be spread across items in proportion, and should a stated receipt total be checked (the `plain` reader checks none)?

2. **Discounts and coupons:** amounts can't be negative, so "-2.00 off", multi-buy deals, loyalty points and gift-card redemptions can't be recorded. How should they reduce a line or a whole purchase, and who gets the benefit?

3. **Editing mistakes:** there is no way to correct a merchant, date, currency, description or amount, or to add or remove a line. Undoing and retyping loses the splits, gifts, returns and ids.

4. **Who paid, and who owes whom:** the tool records who items are for but not who paid or from which card or cash. A household will likely want balances and settling up, as Splitwise offers.

5. **Categories and budgets:** "how much do we spend on groceries, and are we over this month?" is usually the main question, and people and projects can't answer it. Other tools offer categories or tags, monthly limits and period reports.

6. **Totals by period:** `totals` covers all time only. It needs date ranges and month-by-month views, and a decision on whether a return counts in the month of purchase or the month the money came back.

7. **Photos and PDFs:** people have paper slips and email receipts, not tidy text files. They will want to attach the original for warranties, returns and tax, and eventually have it read automatically.

8. **Matching the bank statement:** without importing card or bank transactions, nobody can tell which purchases are missing, entered twice or charged differently. This also covers preauthorisations and later-added tips.

9. **Duplicates that slip through or cry wolf:** a receipt and a hand entry differing by a cent, merchant spelling or date won't be flagged, while two identical coffees on one day will be. A wrongly removed duplicate also cannot be brought back, unlike an undone purchase.

10. **Foreign currency:** on a trip, the card is charged in the home currency at a rate with fees. Should the tool store that charged amount and give one combined total across currencies?

11. **Partial returns and refunds:** returns are by amount only, so returning 1 of 3 items leaves quantity splits wrong, and on a split line the refund may belong to just one person. Refunds as store credit, exchanges, restocking fees and refunds larger than the price paid also have no place.

12. **Return windows and warranties:** people want a reminder before the return period closes, and to find the receipt when an appliance breaks a year later.

13. **Recurring costs:** rent, subscriptions and utilities have to be typed in every time. Should they repeat automatically, with a warning when the price changes?

14. **Managing people, projects and rules:** they can't be renamed, merged, archived or removed, so a moved-out flatmate, a finished project or a typo stays forever. Rules can't be edited or reordered either, and "milk" also matches "milk chocolate".

15. **Money coming in that isn't a return:** reimbursements from work or insurance, cashback, rebates and selling an item all reduce what something really cost.

16. **Gift secrecy and gifts outside the household:** anyone using the tool can see their own surprise in `gift-year` or the purchase list. Recipients such as grandparents or friends must also be added as "people", which clutters every totals report.

17. **Several users and easy entry:** a command line with JSON and ids is unlikely to work for a household at the shop. Who will enter things, from what device, and is there any need to see who added or changed what?

18. **Privacy and safety of the data:** this is a detailed record of a family's life. Are backups to be scheduled, encrypted and kept off the machine, and can a backup be restored after later versions change the format?

19. **Export:** people will want CSV or spreadsheet output for taxes, an accountant or moving to another tool, separate from the engine's own backup.

20. **Local formats in receipts:** real receipts use decimal commas, day-first dates, weighed goods (0.452 kg) and returns printed as negative lines. Which shops and countries must the readers handle first?
