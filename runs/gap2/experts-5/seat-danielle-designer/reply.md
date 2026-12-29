1. **There is no way to correct a purchase.** A wrong date, amount, merchant or currency, or a missed line, means undoing and retyping it, which loses its splits, gifts and returns (and a receipt can't be fixed this way without editing the file). People need to edit a purchase and its lines in place.

2. **Real receipts have tax, tips, discounts, coupons, deposits and rounding, but amounts can't be negative.** Decide how these are entered and shared across lines, and have the `plain` reader check a printed total, or household totals won't match the bank statement.

3. **Totals have no date range.** The first household question is "what did we spend this month, and on whom or what?", so `totals` needs `from` and `to`, with a stated rule for whether a return counts in its own month or the purchase's.

4. **Nothing records who paid.** A household sharing costs will want "who owes whom" and a way to record settling up, as Splitwise does; adding the payer later leaves all the old purchases blank.

5. **People, projects and gifts' recipients can't be renamed, merged, archived or removed, and two can have the same name.** A typo or a finished project stays forever, and giving a gift to a friend adds them to every household `totals`.

6. **A wrong rule is hard to spot and clean up.** "oil" also matches "toilet paper", there is no preview or reordering, and undoing the rule leaves its lines assigned; offer a dry run and a way to unassign everything a rule did.

7. **Removing a duplicate can't be reversed, and it always removes the later entry.** The later one may be the better one, with itemised lines and assignments, so show both side by side, let the person choose which to keep, and make the removal undoable.

8. **Errors and failed receipts don't say what to fix.** A bad receipt should name the offending line, and a waiting receipt that fails on retry shouldn't discard its stored text and report only an id.

9. **Waiting receipts can't be viewed or cancelled.** Someone who gives up and types the purchase in, or runs `receipt-read` again during an outage, will get a second copy at the next retry, possibly without it being flagged if the merchant is spelled differently.

10. **Using it means copying opaque ids between JSON commands.** Everyday use needs names accepted in place of ids, a list of just the unassigned lines, and a way to assign or split a whole receipt in one step.

11. **Gift surprises are visible to everyone who uses the tool.** `gift-year`, search and `purchase-list` show the recipient what they're getting, so ask whether gifts need hiding until a chosen date.

12. **Backups depend on someone remembering, and writing over the old file is risky.** An interrupted or mistaken `backup` can destroy the only good copy, so write safely, refuse to overwrite without being told to, and offer a CSV export that people can open in a spreadsheet.