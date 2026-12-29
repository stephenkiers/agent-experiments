1. **No way to fix a mistake in a purchase.** A wrong merchant, date, currency, amount or missing line can only be handled by undoing and retyping, which loses splits, gifts, reasons and returns. A misread receipt is the everyday case, so add an edit command.

2. **Receipt lines that aren't simple items.** Real receipts have tax, tips, delivery fees, discounts, coupons, deposits and rounding, but amounts can't be negative and nothing spreads an extra charge across the lines' owners. Without that, totals won't match the bank statement, or everyone's share is quietly wrong.

3. **Who paid, and who owes whom.** A household splitting costs will expect to record the payer, see balances and mark settlements, as Splitwise does. Without this the person still does the sum on paper.

4. **The same receipt entered twice by two people, or slightly differently.** The exact merchant and total match misses "Corner Mkt" or a typo, and flags two real identical coffees. Nothing shows the two purchases' lines side by side, and `keep:false` may discard the copy that had the splits and gifts, with no stated way to get it back through `undo`/`redo`.

5. **Returns on things that were split, gifted or entered wrongly.** A refund may belong to one person's share (they returned their one of two items), can be for a quantity rather than an amount, or cover a whole receipt. Also say what happens when a line with returns is re-split, since past per-person totals will shift.

6. **People and projects can't be renamed, merged or retired.** A typo, a duplicate "Ana", a finished kitchen project or a flatmate who moves out stays forever in every list and total, and two identical names can't be told apart.

7. **Totals have no date range.** "What did we spend in March, and on what?" is probably the most common question, but `totals` covers all time and there are no categories or budgets, or a per-person breakdown of which lines make up a figure.

8. **Rules match too much and can't be checked.** "oat" also catches "coat" and "goat cheese", and the earliest rule beats a more specific later one. There is no preview, edit or reorder, and undoing a bad rule leaves all its assignments in place to be fixed line by line.

9. **Gift surprises and gift timing.** If others in the household can run `purchase-list` or `gift-year`, they see their own presents. Gifts are also dated by purchase, so a December purchase for a January birthday lands in the wrong year, and there is no way to plan or budget who still needs a gift.

10. **Receipts stuck or failing.** A waiting receipt can't be viewed or cancelled, a failed retry drops the stored text and returns only an ID with no file or reason, and retrying after typing it in by hand creates a double. Parse errors should also say which line is wrong.

11. **Raw JSON and opaque IDs are unusable for daily entry.** People will need to assign by name, find a line without copying IDs, split a whole receipt at once and see readable output, so decide whether this CLI is only the engine behind a UI.

12. **Backup and restore safety.** Backup silently overwrites any existing file, is manual, and can only restore into an empty database. A mistyped path or an old backup format could lose the household's only copy, so confirm overwrites and promise that newer versions restore older backups.