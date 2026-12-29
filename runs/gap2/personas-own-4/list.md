1. Nothing can be edited: not a mistyped amount, date, merchant or line. Undoing and re-entering gives new ids and loses splits, returns and gift marks.

2. Real receipts have discounts, coupons, tax, tips, deposits and cash rounding, but there are no negative or receipt-level amounts. Say how these are spread over lines, so that totals match what was actually paid.

3. Nothing records who paid or what has been paid back. Flatmates, separated parents and employer claims can see what things were for, but not who owes whom.

4. `totals` covers all time only. People need a month, a tax year or a settlement period, and must know whether a later return counts on its own date or the purchase date.

5. T9 says old amounts keep their value, but an existing `"1200.50"` JPY cannot be printed with no decimals. Decide whether to reject, round or preserve it, including when restoring old backups.

6. `duplicate-resolve` with `keep:false` removes a purchase with no way back, although two identical coffees on one day are quite normal. It should be undoable.

7. A foreign card purchase has no record of what the bank actually charged in the home currency. Totals for different currencies can never be brought together.

8. People and projects cannot be renamed, merged or retired. A typo, a second "Ana", a finished job or a departed flatmate stays in every list.

9. The original receipt, as text or photo, is not kept with the purchase. It is needed for warranties, returns, tax and disputes.

10. A waiting receipt that fails on `receipt-retry` is dropped along with its stored text, possibly after the paper and file are gone. Keep it until the user discards it, and let them see or cancel waiting receipts.

11. `line-assign`, `line-split` and gift marks can overwrite earlier work with no undo or history. Where money is disputed, people need to see what changed and when.

12. A line can be for a person or a project, but has no category such as medicine, school or materials. Tax claims and custody agreements usually depend on the kind of expense.

13. A rule for "oat" also catches "coat", and rules cannot be limited by merchant, split a cost, be edited or be reordered. A wrong rule's past assignments must be fixed line by line.

14. A return gives only an amount: not how many items, whether it became store credit, or whether it was an exchange. A fully returned present still appears in `gift-year`, apparently at `"0.00"` and still counted.

15. A gift goes to one person as a whole line, so three of the same toy for three children, or a present funded with siblings, is awkward. There is also no way to hide surprises from a recipient who shares the computer.

16. There is no export to a spreadsheet or a readable report for an accountant, employer or other parent. A backup only this engine can read does not serve that.

17. Duplicate detection misses the same shop spelled differently between a typed entry and a receipt. Undoing or restoring the earlier purchase also leaves open what `duplicate_of` on the later one should say.

18. Real shops print many layouts, comma decimals and long item codes, and most people have paper or photos rather than text files. Ask how receipts are supposed to get in.

19. JSON typed at a command line with opaque ids is unusable for most of these people. Ask who the front end is, and whether two people will use it at once.
