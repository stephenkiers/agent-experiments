1. **Fixing a mistake:** What happens when someone mistypes a price, date or merchant? With no edit command, they have to undo and re-enter the purchase, losing its splits, gifts and returns, so I'd want `purchase-edit` and `line-edit`.

2. **Real receipts don't add up as lines:** Tax, tips, coupons, discounts, bottle deposits and rounding are everywhere, but there's no clear way to record a negative line or spread an extra cost across items. How does the household get a total that matches the bank statement?

3. **Who paid:** We record who an item is *for* but not who bought it or with what card or cash. Without that, nobody can answer "who owes whom" or settle up, which is the core of tools like Splitwise.

4. **Getting data in:** Real households have paper slips, photos, emailed receipts and bank exports, and I haven't seen evidence that any of them look like `plain` or `columns`. If everything gets typed by hand, I expect people to quit within weeks, so which sources do they actually have?

5. **"What did we spend this month?"** `totals` has no date range and there are no categories or budgets, so groceries versus household versus fun can't be answered. What decision is the user trying to make with these numbers?

6. **Surprise gifts:** If Ana can run `gift-year` or `purchase-list` on the shared household database, Ana sees their own present. Does the tool need hidden gifts, or is it really for one bookkeeper only?

7. **People and projects are forever:** A typo, a double-added "Ana", a finished kitchen or a roommate who moves out can't be renamed, merged or archived.

8. **Duplicates in daily life:** Two identical coffees get flagged, while the same receipt entered as "Corner Mkt" slips through. A wrong `keep:false` also removes a real purchase with no stated way back, unlike `undo`.

9. **Returns are messier than one line:** People return a whole bag, exchange items or get store credit, and the refund often lands next month. Should spending drop in the month of purchase or the month of the refund, and what happens to a returned gift?

10. **Rules misfire:** A rule for "oil" also catches "foil", rules can't split a line, and a bad `rule-apply` can't be reversed in one step. Users need a preview, edits and bulk undo, or they'll stop trusting the assignments.

11. **Getting data out:** A backup only this engine can read doesn't help with taxes, reimbursements or a spreadsheet, so I'd add CSV export. Who will remember to run the backup at all?

12. **Return windows and warranties:** "Can we still take this back, and where's the proof?" is a big reason people keep receipts. Keeping the original receipt and a return-by or warranty date may be worth more than a second reader.