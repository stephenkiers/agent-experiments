1. **Who paid:** nothing records which person or account paid for a purchase, so the tool can't say who owes whom or record a repayment, which is the core of tools like Splitwise. Flatmates and co-owners need this before anything else.

2. **Discounts, tax, tips and delivery:** real receipts have coupons, deposits, rounding and tax added at the bottom, but there are no negative lines or receipt-level charges. Decide how these are entered and how they are shared across lines and people.

3. **Correcting a purchase:** a wrong date, merchant, amount or missed line can only be fixed by undoing and re-entering, which loses splits, gift marks and returns. People need to edit in place.

4. **Old amounts under the new decimals:** a stored JPY or KRW amount such as `"1200.50"` can't both keep its value and print with no decimals. Decide whether to reject, round or preserve these, including when they come from old backups or waiting receipts.

5. **Getting receipts in:** people have paper slips, photos, emailed invoices and bank statements, not files in these two layouts. Without photo reading or a bank or CSV import, most will stop typing within weeks.

6. **Foreign currency:** there is no way to record what the card was actually charged in the home currency, or to see one total for a trip or project across currencies.

7. **Totals by period:** `totals` covers all time and one currency, so "what did we spend in March" or "on the kitchen this year, by shop" has no direct answer. Budgets per project or month are the usual next request.

8. **Money coming back that isn't a return:** employer reimbursements, client repayments, warranty payouts and price adjustments have nowhere to go. Store credit and exchanges also differ from money refunded.

9. **Duplicate detection:** two identical coffees on one day are flagged, while the same purchase with a different shop spelling or a card date one day later is missed. A suspected copy also counts in totals until someone resolves it.

10. **Irreversible actions:** resolving a duplicate with `keep:false`, or re-splitting, reassigning or re-marking a line, can't be undone. One wrong keystroke can lose real work.

11. **Managing people and projects:** they can't be renamed, merged or closed, and the same name can be added twice. A flatmate moves out or a job finishes, and they stay in every list.

12. **Gift secrecy:** anyone using the tool, including the recipient, can see the gifts through lists, search and `gift-year`. A shared household needs a way to hide them.

13. **Rules that are too blunt:** a rule for "tea" also matches "steak", and rules can't consider the shop or split a cost such as rent supplies three ways. There is no preview before `rule-apply` and no way to reverse what a bad rule did.

14. **Export:** an accountant, employer or client needs a spreadsheet for one project or period. A private-format backup doesn't serve that.

15. **Proof and deadlines:** people need the original receipt attached for tax, expense claims and warranties. They also miss return windows that the tool could remind them of.

16. **Returns followed by changes:** re-splitting a line after a return silently moves the refund between people, even if they have already settled. A return also can't say that one particular person's item went back.

17. **Other currencies' decimals:** OMR, JOD and TND use three decimals, and CLP and VND are among those using none. The T9 table would treat all of them as two.

18. **Several people at once:** two household members may enter or return things at the same moment. Require that this can't exceed a line's amount or slip past the duplicate check, and consider recording who made each change.

19. **Failed or stuck waiting receipts:** a receipt that fails on retry is dropped along with its stored text, and a waiting one can't be viewed or cancelled. Someone who has thrown away the file loses it.

20. **Privacy and erasure:** undone and removed purchases may stay in the database and backups, which hold a household's spending and gifts in whatever layout the engine chooses. Ask whether backups need encryption and whether people can erase things for good.
