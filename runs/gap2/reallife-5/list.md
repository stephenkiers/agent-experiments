1. **Receipt-level money that isn't an item:** tax added at the till, tips, delivery fees, deposits, rounding, whole-receipt discounts and coupons have nowhere to go. Without negative or adjustment lines that can be spread across the items, totals won't match what was actually paid.

2. **Editing mistakes:** a wrong merchant, date, currency, amount or missing line can only be fixed by undoing and re-entering, which loses splits, gift marks, returns and reasons. Should purchases and lines be editable?

3. **Who paid, and who owes whom:** the tool records who items are for but not who paid or how (cash, which card or account). A household will want balances, settling up and matching against bank statements.

4. **Budgets and period reports:** `totals` covers all time only. People usually ask "what did we spend this month, by category (groceries, household and so on), against a budget?", and there are no categories at all.

5. **Real receipts are photos, PDFs and emails:** nobody types `plain` or `columns` files by hand. What actually produces these, and do we need OCR or bank and card import, plus a way to review and correct what was read before it counts?

6. **Keeping the original receipt:** warranties, returns, taxes and disputes need the image or file itself, attached to the purchase and included in backups.

7. **Return and warranty deadlines:** other tools remind you before a return window or warranty closes, and can find the receipt for a broken appliance years later.

8. **Refunds that don't fit a line:** restocking fees, returned shipping or tax, price adjustments, store credit, gift cards, and exchanges are all common. It also matters whether the refund has actually arrived, and `totals` can't show spending net of returns by the month the money came back.

9. **Duplicate detection misses and false alarms:** the same receipt entered with a slightly different merchant name ("Corner Mkt") or date slips through, while two identical coffees on one day are flagged every time. It also needs checking after corrections, and against undone or restored entries.

10. **Foreign currency:** there's no home currency or exchange rate, so a holiday's spending or a foreign-card purchase can't be added into one figure, and every report has to be run per currency.

11. **Recurring expenses:** rent, subscriptions and utilities have to be entered by hand each time, with no warning when one is missed or its price goes up.

12. **People and projects change:** they can't be renamed, merged, deleted or archived, so typos, duplicate "Ana"s, someone moving out and finished projects stay in every list forever.

13. **Default splits and groups:** households split the same way repeatedly ("us two 60/40", "everyone"), but rules can only give a whole line to one target, matched on the description. Rules by merchant, rules that split, and priority or editing would cut most of the typing.

14. **Several people using it:** a command line with a database URL won't work for a household at the shop. Who enters things, from which device, who can see or change what, and can we tell who did it?

15. **Gift secrecy:** if the recipient uses the same tool, searches, totals and `gift-year` spoil the surprise. Gifts also need recipients outside the household without them showing up as people in the accounts, plus gifts received and ideas or plans.

16. **Retries and double submission:** if the connection drops or two people act at once, the caller can't tell whether a purchase was saved, and `receipt-retry` or two simultaneous returns could double-add or exceed the line. Should repeated requests be safe and concurrent ones be handled?

17. **Automatic, safe backups:** manual backup that only restores into an empty database will be forgotten, and overwriting the same file can destroy the only good copy. Scheduling, versions, encryption (this is private financial data) and restoring backups from older versions need deciding.

18. **Getting data out:** there is no CSV or spreadsheet export for taxes, expense claims or moving to another tool, and no import of existing history.

19. **Items bought for work or to be reimbursed:** people need to flag tax-deductible, warranty, insurance or employer-claimable items and track whether they've been paid back.

20. **Real-world receipt variety:** weighed goods (0.452 kg), comma decimals, other date formats, discount lines, and products printed as cryptic codes ("OATMLK 1L") will make the current readers reject receipts and rules fail to match.
