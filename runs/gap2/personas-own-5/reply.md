## PEOPLE

1. **Priya** rents a flat with two others and is paid monthly, with little left by the last week. They front the grocery and utility bills because their card has the higher limit, then chase the others by text. Rent and internet go out on the same days every month, and the shopping is whatever someone picked up on the way home.

2. **Marek** is a self-employed electrician who buys materials for several customer jobs in one trip to the wholesaler, often with the family's things on the same receipt. They are registered for VAT and do the books in a panic each quarter. Receipts live in the van, fading, and offcuts and unused parts regularly go back.

3. **Dolores** is retired and has power of attorney for a 91-year-old parent, buying their food, medicines and care supplies, sometimes with the parent's money and sometimes with their own. Siblings who live far away ask where the money went. Dolores pays cash at the market and distrusts anything they can't show on paper.

4. **Kenji and Sam** are a couple with two children who keep some money joint and some separate. Sam earns about twice as much, so they share costs unevenly. Birthdays and Christmas are bought months ahead and hidden around the house.

5. **Aisha** works on contract between Kuwait, Japan and Europe, spending in four currencies in a month, mostly by a card issued in a fifth. Employers repay some of it weeks later, at their own exchange rate. Aisha lives out of a suitcase and keeps little paper.

6. **Tom** is paying off debt on an irregular hospitality wage and shops in small amounts, often several times a day at the same shop. They use coupons, loyalty points and buy-now-pay-later, and return things when the month runs short. They check what they've spent late at night, on a phone.

## GAPS

1. **Nobody records who paid.** `for` says who an item was for, so the tool cannot say who owes whom, record a repayment, or tell a parent's money from Dolores's own.

2. **A stored purchase cannot be corrected.** A wrong date, amount or currency, or a missed line, means undoing and re-entering it, which loses splits, returns, gift marks and reasons.

3. **Real receipts have discounts, coupons, tax, tips, delivery fees, bottle deposits and cash rounding.** Amounts cannot be negative and there is no receipt-level adjustment, so say how these are entered and shared, and whether the recorded total must match what was actually paid.

4. **`totals` covers all time only.** People need this month, this quarter or one trip, ideally for one person or project, with the lines behind each figure.

5. **T9 conflicts with data already stored.** An old `"12.50"` in JPY or KRW cannot both keep its value and print with no decimals, and old two-decimal dinar amounts need a stated conversion too.

6. **Money comes back in ways other than a return to the shop.** Employer expenses, insurance, a friend paying their part or a price adjustment need their own record, including what has been claimed and what is still outstanding.

7. **There is no home currency.** Someone abroad needs to keep what the card was actually charged, see one combined total, and record a refund that came back at a different rate.

8. **There are no categories, tax details or business/private mark.** "For whom" does not say whether something was food, medicine or materials, or how much VAT is reclaimable.

9. **The original receipt is not kept.** Proof for siblings, tax, warranties and returns needs the photo or text attached, and ideally a return-by or warranty date.

10. **Getting purchases in is too much work for daily use.** Other tools take a phone photo, read e-mail receipts or import bank and card statements, and match these against purchases already entered.

11. **The duplicate check is wrong in both directions.** Two identical coffees in one day get flagged, while a re-entry with a slightly different shop name is missed; `keep:false` also appears to be permanent, unlike every other removal.

12. **A receipt that fails on `receipt-retry` is thrown away.** The user may no longer have the file, so keep the text and the reason until they fix or dismiss it, and let them cancel a waiting receipt.

13. **People and projects can only be added.** There is no rename, merge or archive for a typo, a flatmate who moved out or a finished job.

14. **Rules are too blunt.** "oat" also matches "coat", and a rule cannot split, depend on the shop, be reordered or cope with till abbreviations such as `OAT MLK 1L`.

15. **Regular costs and usual splits must be typed every time.** Rent, subscriptions, instalments and "we always split this 65/35" call for recurring purchases and saved splits.

16. **Gifts are exposed to anyone who looks.** If a household shares the tool, search, totals and `gift-year` spoil surprises; there is also no way to record gift ideas, budgets or gifts received.

17. **Quantities must be whole numbers.** Food sold by weight, fuel and cable by the metre (0.45 kg, 37.2 litres) cannot be recorded faithfully or split by quantity.

18. **Nothing can be exported for someone else.** An accountant, sibling or employer needs a CSV or a readable statement, not a backup file.

19. **It is a command line on one database.** Decide how someone like Tom or Sam would use it from a phone, whether several people can use it at once, and who may see or change what.

20. **The decimals table is incomplete.** Other currencies also use zero or three decimals (for example VND, CLP, ISK, OMR, JOD and TND), and they would be handled wrongly as two-decimal ones.