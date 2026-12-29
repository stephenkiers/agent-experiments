1. **Nothing can be corrected.** A mistyped price, date or merchant, or a forgotten line, means undoing the purchase and typing it again, losing its splits, gifts and returns. Can purchases and lines be edited in place?
2. **Old yen or dinar amounts may not fit the new rule.** Something like `"1200.50"` JPY can already be stored, or a KWD value that was rounded to two decimals on entry. Should the engine round it, keep printing it as it is, or list it for a person to fix, and what about its shares, returns and old backups?
3. **Real receipts have discounts, coupons, tax, tips, deposits and fees.** There are no negative lines or purchase-level adjustments, so the total often won't match what was paid. How should these be entered and spread across people?
4. **Nobody records who paid.** A household will soon ask who owes whom, which needs a payer on each purchase, balances and a way to record settling up, as Splitwise does.
5. **Gift surprises get spoiled.** Anyone using the tool can see in `purchase-list` or `gift-person` what was bought for them. Do gifts need hiding, or is only one person ever using it?
6. **Spending can't be seen by month or kind.** `totals` has no date range and there are no categories or budgets, so "what did we spend on groceries in March?" has no answer.
7. **People have paper receipts, photos and emailed PDFs, not tidy text files.** How will purchases actually get in, and should the original be kept and attached for returns, warranties or tax?
8. **Undo and returns can collide.** After undoing a return and entering a new one, redoing the first could give back more than the line cost. That redo should presumably be a `conflict`.
9. **Removing a duplicate is permanent, and the copy removed may be the better one.** The later entry may hold the splits, gifts or returns, and two identical coffees on one day are quite normal. Should removal be undoable, or the two be merged?
10. **Many real duplicates will slip through.** The bank or shop may spell the merchant differently, or the date may be a day off, and running `receipt-read` again on a waiting receipt's file adds it twice after `receipt-retry`. Should near matches and waiting receipts be checked too?
11. **Household costs are usually shared the same way every time.** Rules can only give a whole line to one target, so they need to apply splits, perhaps also by merchant or to a whole receipt.
12. **Rules match inside words and can't be edited or reordered.** A rule for "oat" also takes "coat", and fixing a bad rule doesn't fix the lines it already assigned.
13. **People and projects can't be renamed, merged, archived or removed.** Typos, two entries for "Ana", finished projects and someone moving out will all happen.
14. **Returns are messier than an amount off a line.** On a split line, one person's item may be the one going back, and there are also exchanges, store credit and refunds of a whole receipt. Should a return name the quantity or the share?
15. **Foreign purchases are never combined.** After a holiday, the household will want one total in its home currency, using the rate or the amount the card was actually charged.
16. **Regular costs must be typed every time.** Rent, subscriptions and utilities call for recurring purchases.
17. **Nothing checks against the bank or card statement.** Without a payment method and statement import, nobody can tell which purchases are missing.
18. **The data can't easily be taken elsewhere.** The backup is only for this engine, so an export to CSV or a spreadsheet would help with tax, expense claims and sharing.
19. **Backups depend on someone remembering, and each can overwrite the last good one.** Should they be automatic, dated and kept off the computer?
20. **A command line won't work at the shop or for everyone at home.** Who will use this, from which devices, and do you need to know who entered or changed each thing?
