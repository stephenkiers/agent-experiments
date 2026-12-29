## PEOPLE

1. **Marta** shares a flat with two friends in Lisbon. One of them usually pays for the groceries on their own card and the others transfer money back when they remember, often in round sums. Marta earns irregularly from bar shifts and tips, and knows the account balance to within a few euros. They also buy things for the flat that everyone uses and nobody wants to argue about.

2. **Devon** is a parent of three in Ohio who does a big warehouse-store run every other week, with coupons, instant rebates, sales tax and bottle deposits on the same receipt. Devon and their partner have both joint and separate cards, and budget month by month from two paychecks. Something goes back to the shop almost every week, sometimes without the receipt.

3. **Kenji** is a freelance illustrator in Osaka who buys supplies for client jobs and for home, often in one transaction. Some costs are billed back to clients, and some are deducted at tax time. Kenji pays by cash, transit card and credit card, and orders from overseas shops in dollars and euros.

4. **Aisha** is renovating an old house over two years, with a fixed loan and a contingency that is shrinking. They pay deposits to tradespeople weeks before the work is done, buy materials in bulk and return the surplus. Warranties and invoices matter, because disputes and insurance claims happen.

5. **Ron** is a retiree who loves giving presents to grandchildren, buying them months ahead at sales and hiding them. Ron shares a computer with their spouse, pays mostly by card and keeps paper receipts in a shoebox. Their eyesight and patience for typing are limited.

6. **Farah** works in Kuwait, sends money to family in Jordan and travels often for work. They pay in dinars, dirhams, pounds and dollars, and their employer reimburses some expenses weeks later at its own exchange rate. Much of what Farah buys is for relatives, who sometimes pay part of it back.

## GAPS

1. There is nowhere to put tax, tips, delivery fees, deposits, coupons or whole-receipt discounts, since a total is only the sum of positive lines. Real receipts won't match what was paid, so we need adjustment lines and a rule for sharing them across people.
2. Nothing records who paid or how (which person, card or cash). Without that there are no balances, no "Ben owes Ana", no recording of paybacks and no matching against a bank statement.
3. A purchase can't be edited: a wrong date or amount, or a missed line, means undoing it and typing it again, losing its splits, gifts and returns. Misread receipts will make this routine.
4. `totals` covers all time only. People budget by month, year or project phase, so it needs a date range, and a decision on whether a January refund counts in January or against the December purchase.
5. T9 says stored amounts keep their value, but an earlier `"1200.50"` JPY can't be printed with no decimals. We need to decide whether to round, reject or grandfather such values, including those in old backups.
6. T9's table is incomplete: CLP, ISK and VND normally use no decimals, and JOD, OMR and TND use three. Jordanian purchases would be wrong from the start, and changing this later repeats the migration problem.
7. Amounts in different currencies can never be combined, and there is no record of what the card or employer actually charged or repaid in the home currency. A trip or an imported order therefore has no single cost.
8. Reading receipts covers only two tidy text layouts, while people have photos, PDFs, emails and till codes such as `ORG OAT MLK 1L`. Ask where these text files will come from, or most purchases will be typed by hand.
9. Duplicate detection misses the same purchase when the typed and scanned merchant names or dates differ slightly, which is likely after typing in a receipt that was still waiting for its reader. `keep:false` also has no stated way back if chosen by mistake.
10. A return on a shared line is always divided among everyone, even when only one person's item went back. Re-splitting the line later also silently changes who got past refunds.
11. Refunds don't always fit "up to the line amount on one line": exchanges, store credit, price adjustments, returned shipping and returns without an identified receipt all happen.
12. An item can't be both for a person and for a project, and there are no categories such as groceries or materials. Kenji can't say "paint, for this client job, deductible, to be reimbursed".
13. People and projects can't be renamed, merged, archived or removed. Typos, two entries for "Sam", flatmates who move out and finished projects stay in every list.
14. Rules match any substring, so "ham" catches "shampoo", and they can't consider the merchant or produce a split. There is also no way to edit or reorder them.
15. There is no export to CSV or a spreadsheet, and no report of one project's or person's line items. Accountants, employers, clients and insurers need those, and a backup file doesn't serve them.
16. The receipt itself isn't kept or linked to the purchase, and there are no return-by or warranty dates. Proof is what people go looking for when something breaks.
17. Gifts are visible to anyone using the tool, including the recipient, and recipients must be added as people, which clutters household totals. A returned gift also still counts as a gift of zero.
18. Projects have no budget, and deposits, instalments and money still owed can't be told apart from finished purchases. Someone renovating can't see what is left to spend.
19. A waiting receipt can't be viewed or discarded, and retry only happens when someone remembers to run it. A receipt that fails on retry disappears, leaving only an ID that no longer appears in any list, so its text and filename are lost.
20. It is unclear who else uses this and from where: a command line on one database suits few households. Shared entry, phone capture, privacy between users and automatic, protected backups need a decision.