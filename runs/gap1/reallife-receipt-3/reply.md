1. **Tax and tip have nowhere to go.** The diner's items come to 53.64, but the card was charged 66.80 (2.97 tax and 10.19 tip). Should these be allocated to people in proportion to their items, split evenly, or left unassigned, and can the tip be added later when only the itemised bill was entered first?

2. **A purchase can't be corrected.** A wrong price, date, merchant or missing line means undoing and re-entering it, which loses splits, gifts, returns and reasons, so editing is needed, ideally with a history of changes.

3. **One purchase can arrive as two slips.** Here the merchant is written differently (`#0319` and `319`), the totals differ (56.61 and 66.80) and the times disagree, so entering both would count the meal twice without any duplicate warning. There should be a way to attach or merge slips into one purchase.

4. **Discounts, coupons and other reductions can't be entered,** because amounts have no sign. Decide how to record item discounts, whole-bill discounts, deposits, rounding, gift cards and loyalty points, and whether reductions are shared across lines.

5. **The tool doesn't record who paid or who owes whom.** A household will probably want the payer (possibly more than one), balances and "settle up", as shared-expense apps offer.

6. **Real receipts won't match either reader.** Is the person expected to retype bills like this one, or is photo or email import needed, with a review step before saving and a check that the lines add up to the amount paid?

7. **Returns cover only a line's price.** A real refund may include tax, arrive as store credit or an exchange, cover a whole purchase, or concern a tip or fee, and the person may want to track refunds promised but not yet received.

8. **There is no record of the payment method or link to the bank statement.** Without the amount actually charged, card and account, the person can't reconcile, spot missing purchases or tell a pending charge from the final one.

9. **Foreign purchases are charged in the home currency.** Should the engine store the converted amount, exchange rate and card fee, so there can be one combined total?

10. **Reports can't answer "what did we spend this month?"** `totals` has no date range, and there are no categories (groceries, dining, household), budgets or comparisons over time.

11. **People and projects can't be renamed, merged or removed.** A typo, a child who was entered twice or a finished kitchen project stays in every list forever.

12. **Assigning lines one at a time is slow.** It would help to assign or split a whole receipt at once, save a usual split (such as "household 50/50"), and map "Guest 01" and "Guest 02" to people.

13. **Duplicate detection can be wrong both ways.** Two identical coffees on one day get flagged, while a different merchant spelling, a date a day off or an added tip hides a real duplicate. Should a receipt number, time or card digits be used, and can cases be flagged by hand?

14. **Simple text rules will misfire.** "tea" matches "steak", receipt abbreviations vary by shop, and rules can't be edited, reordered or limited to a merchant, nor can their past mistakes be reversed in one step.

15. **Receipts have free and nested lines.** Should "No Beverage 0.00" and included sides be kept, and should a priced modifier such as the 3.98 pancakes stay tied to the omelette so they are split or returned together?

16. **The original receipt isn't kept.** For warranties, returns and tax claims the person may want the image or text, notes, and reminders before a return window or warranty ends.

17. **Gift surprises can be spoiled.** If the recipient uses the same tool, they can see the item, price and gift mark, so consider whether users and hidden entries are needed.

18. **It's unclear how a household would actually use it.** A command line with a local connection string doesn't let two people enter purchases from their phones, and it has no logins or protection against both editing at once.

19. **Data safety depends on someone remembering to run `backup`.** Ask about automatic backups, encryption of the file, not silently overwriting the only good copy, and CSV export for spreadsheets or tax time.

20. **Recurring costs have to be typed every time.** Rent, utilities and subscriptions could repeat automatically, with a warning when the price changes.