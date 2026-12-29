## PEOPLE

1. **Priya** shares a flat with two friends and is paid monthly. One of them usually pays for the groceries and another for the bills, and they square up irregularly over bank transfers. Money is tight in the last week of each month, and Priya often buys on a credit card to bridge it.

2. **Marek** is a self-employed carpenter who buys materials for clients and for his own house, often in the same trip to the same shop. He pays by business card, personal card or cash, whichever is in his pocket. His receipts live in the van, and his accountant sees them once a year, late.

3. **Dolores** is retired, lives on a pension and watches every amount. She buys presents all year for seven grandchildren and hides them until birthdays and Christmas. She uses coupons and loyalty points, returns things often, and shares a computer with her husband.

4. **Kenji and Amara** keep one household between them, with some money pooled and some separate. Both shop, sometimes each photographing or filing the same receipt, and they disagree now and then about what counted as shared. They have a toddler, a mortgage and little spare time.

5. **Tomás** works abroad for weeks at a time and spends in yen, dinars, dong and euros. His cards charge him in his home currency at rates he only sees later. His employer reimburses some of what he spends, slowly and not always in full.

6. **Ruth** manages her own money and also her elderly father's, under a power of attorney. Her siblings ask every so often where his money went. She pays many of the same bills every month and has to be able to show proof years later.

## GAPS

1. A stored purchase can't be corrected: a wrong date, merchant, amount or missed line means undoing and re-entering it, which loses its ids, splits, gifts and returns. Should purchases and lines be editable, ideally with a history of what changed?

2. Real receipts have discounts, coupons, tax, tips, deposits and cash rounding, but every amount is unsigned and `columns` demands that `TOTAL` equal the item sum. How should these be entered and shared among lines so that the total matches what was actually paid?

3. Nothing records who paid or how (which person, card, cash or voucher). Without that there's no "who owes whom", no settling up, and no matching against a bank statement.

4. The currency table is wrong for several real currencies: `OMR`, `JOD` and `TND` have three decimals, and `VND`, `CLP` and `ISK` have none. Changing this after data is stored is much harder than fixing it now.

5. T9 says old amounts keep their value, but a stored `JPY` or `KRW` amount such as `"1200.50"` can't be printed with no decimals, and old splits of whole yen may have fractional shares. What should the upgrade do with these, and must backups made before T9 still restore?

6. `totals` has no date range, so nobody can ask what was spent this month or this tax year, or what a project cost over a period. It also needs deciding whether a return counts on the purchase date or the return date.

7. Spending in another currency can't be brought into a home currency. Storing the amount the card actually charged, including fees, would matter more than looking up exchange rates.

8. There is no export to CSV or a spreadsheet, and no way to attach the original receipt image or file. An accountant, an employer or a sibling will ask for both.

9. The duplicate check misses the same shop written differently or a date typed one day off, and flags two real identical coffees. It also doesn't say what happens to `duplicate_of` when the earlier purchase is later undone or removed.

10. `duplicate-resolve` with `keep:false` removes a purchase with no way back, even if it carries returns, gifts or hand-made splits and the other copy has none. It should probably be undoable like any other removal.

11. A waiting receipt that fails on retry appears to be dropped along with its stored text, which may be the only copy. Waiting receipts also can't be viewed or cancelled, and trying the same file twice queues it twice.

12. People and projects can't be renamed, merged, archived or removed, and two can share a name. Over years this fills `totals` with typos, finished kitchens and former flatmates.

13. Plain substring rules misfire ("oat" fits "coat"), can't depend on the merchant, can't split a line, and can't be edited or reordered. A usual 50/50 split still has to be typed every time.

14. Nothing handles repeating costs such as rent, subscriptions and utility bills, or warns when an expected one is missing or has gone up.

15. There are no categories (food, fuel, medical, tax-deductible) and no budgets. "For whom" doesn't answer "on what", which is what most comparable tools are used for.

16. Money owed back isn't tracked: employer or client reimbursements, insurance claims, and refunds promised but not yet received. Each needs a state such as claimed, paid or short-paid.

17. Returns record only money, not how many items went back or whose share it was, and they can't exceed the line amount or go to store credit. Return-by and warranty dates, with reminders, are also absent.

18. Search and `purchase-count` use totals before returns, while `totals` subtracts them. The same period can therefore show two different sums with nothing to explain why.

19. It isn't settled whether several people or devices use one database. If they do, gift surprises are visible to everyone, nobody can tell who changed what, and simultaneous entries or returns need to be safe.

20. A command line taking JSON and internal ids is out of reach for most of these people. Is this the engine behind a phone or web app, and if so who builds that, and the photo-to-text reader it would need?