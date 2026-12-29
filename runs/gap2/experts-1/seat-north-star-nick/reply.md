1. **No way to correct a purchase.** A misread price, wrong date or misspelled merchant can only be fixed by undoing and re-entering, which leaves behind its splits, gift marks and returns. Should there be edit commands that keep the old value, as ADR 0005 expects?

2. **Real receipts have tax, tips, discounts, coupons, deposits and delivery fees.** Amounts can't be negative and nothing spreads a receipt-wide charge across lines, so what is recorded may not match what was paid, and `plain` has no total to check it against.

3. **Nobody records who paid.** A household splitting lines will soon ask who owes whom, and to record paying it back; if that is intended, the payer should be captured now, and if not, say it is out of scope.

4. **Is the command line really what the household will use?** ADR 0001 counts what a person sees and uses as part of the product, yet no ticket gets past typed JSON and ids, or turns a paper or emailed receipt into the text the readers need.

5. **`totals` covers all time only.** People will ask what was spent this month or year, by person, project or kind of thing (with budgets perhaps), and nothing records a category or filters totals by date.

6. **People and projects can't be renamed, merged or retired.** A typo, a second "Ana", a finished kitchen or someone moving out stays in every list and total.

7. **Gift surprises aren't protected.** Anyone in the household can see a gift through `gift-year`, `purchase-list` or search, including its recipient, so ask whether that matters.

8. **Waiting and failed receipts are dead ends.** There is no way to discard a waiting one or to see later why one failed, so a receipt typed in by hand during an outage gets added again on retry.

9. **Duplicate matching on exact merchant and total will miss and misfire.** "Corner Mkt" or a card slip that includes a tip slips through, while two identical coffees in one day get flagged; ask whether reading the same receipt twice should be caught more firmly.

10. **Rules will misfire and are hard to repair.** "oat" also matches "goat cheese", an earlier broad rule always beats a later specific one, rules can't split, and undoing a bad rule leaves all its assignments in place.

11. **The original receipt isn't something the person can get back.** For warranties, returns and disputes they will want the receipt text or photo, and perhaps a return-by or warranty date.

12. **Protecting and taking out the data is left to memory.** A household needs scheduled backups, a way to restore without losing newer entries (or an explicit statement that there is none), and a CSV export for spreadsheets or taxes.