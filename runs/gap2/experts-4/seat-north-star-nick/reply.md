1. **Who paid?** Nothing records who paid or with what card or account, so the household can't answer "who owes whom" or match purchases against a bank statement. Is settling up in scope, as in Splitwise-style tools, or deliberately out?

2. **Real receipts don't equal the sum of their items.** Tax, tips, delivery fees, bottle deposits, coupons and whole-basket discounts need a place and a rule for sharing them out. Amounts can't be negative, and the `plain` layout has no printed total to check against.

3. **A typo can't be corrected.** There's no way to edit a merchant, date, currency, quantity or amount, or to add or drop a line, so the only fix is undo and re-enter, which loses splits, gift marks and returns.

4. **"What did we spend this month?" has no answer.** `totals` covers all time, and `purchase-count` can't break a date range down by person or project. The ticket should also say whether a later return counts in the month of the purchase or of the refund.

5. **How does anyone actually enter a week's shopping?** ADR 0001 says what a person sees and uses is part of the product, yet the tickets offer only JSON with opaque ids, and readers accept only two text layouts while a household has paper, photos, emails and PDFs. Is a friendlier front end or importer planned?

6. **There's no "what kind of thing was this".** A household will want groceries, clothing or utilities, with budgets against them, and using projects for this would collide with their meaning as who or what an item is for.

7. **People and projects can never be renamed, merged or retired.** A misspelled name, two "Ana"s, a finished kitchen or a lodger who moves out stays in every list and in `totals` indefinitely.

8. **A mistaken "not a keeper" answer on a duplicate is permanent to the user.** `duplicate-resolve keep:false` has no `redo`, and two identical coffees on the same day are easy to misjudge; meanwhile the same receipt entered with a slightly different merchant spelling is never flagged.

9. **Rules will misfire and can't be cleaned up in bulk.** `oat` matches "coat", a rule can't use the merchant or produce a split (such as rent or groceries always 50/50), and undoing a bad rule leaves every line it assigned as it was.

10. **Gift surprises aren't protected.** In a shared household, Ana can run `gift-year`, `purchase-list` or `gift-person` and see what she is getting, so ask whether that matters and who is allowed to see what.

11. **Money across currencies and cards never comes together.** After a trip, the household will want one figure in its home currency, based on what the card was actually charged, including exchange fees.

12. **Keeping proof and getting data out.** People need the receipt itself, return-by and warranty dates, and a spreadsheet export for taxes or reimbursement; the backup is engine-only, restores only into an empty database, and nothing makes one happen regularly.