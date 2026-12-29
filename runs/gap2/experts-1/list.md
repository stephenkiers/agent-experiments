1. **Purchases can't be corrected.** Fixing a wrong amount, date, merchant, currency or line means undoing and re-entering, which loses splits, assignments, gift marks and returns; should there be edit commands for purchases and lines that keep the old value, as ADR 0005 expects?

2. **Real receipts have tax, tips, fees, discounts, coupons, deposits and rounding.** With no negative or adjustment lines, no way to share a charge across items and no check against the amount paid, totals won't match the bank statement and some receipts may be rejected.

3. **Nobody records who paid, or how.** Ask whether "who owes whom", reimbursements and settling up are wanted or out of scope, since capturing the payer now is far cheaper than backfilling it.

4. **Undo, removal, returns and duplicates collide in unspecified ways.** Define "undone", "removed" and "returned" and what may still be done to each purchase, including whether a mistaken `keep:false` can be reversed, what happens to a `duplicate_of` pointing at an undone original, and whether redoing a return can exceed the line amount.

5. **`totals` covers all time only, and there are no categories or budgets.** "What did we spend on groceries in March, per person?" can't be answered, and it needs deciding whether a return counts in its own month or the purchase's.

6. **Getting receipts in may decide whether the tool gets used.** The readers take only neat text files, so ask whether the household really has photos, PDFs, email receipts or bank and card exports, and whether statement import and matching should come before a second invented layout.

7. **Is a JSON command line what the household will actually use?** Hand-typed JSON and opaque ids shut people out, unknown fields are silently ignored (`"preson"` clears an assignment) and errors are free-form; ask who will type into this, from where, and how you'll know they still do after a month.

8. **Duplicate detection will miss and misfire.** A slightly different merchant name, date or tipped total slips through, two identical coffees get flagged, and re-reading a file or retrying a command needs clearer handling, with both purchases shown side by side.

9. **Backup is the household's safety net, but it is fragile.** It happens only if someone remembers, it silently overwrites and a failed write could destroy the only good copy, restore works only into an empty database, and later engines must still be able to restore old backups.

10. **T9 says old amounts keep their value, but some may not fit the new decimal places.** Decide whether migration rounds, refuses or flags a stored JPY `"1200.50"` or a two-decimal KWD split, including ones arriving from old backups or waiting receipts.

11. **Waiting and failed receipts are dead ends.** A failed retry drops the receipt and returns only an id, and there is no way to discard a waiting one; keep its filename, text and reason, and name the bad line in parse errors.

12. **Nothing helps the household check what needs attention.** Read receipts aren't shown before saving, and there is no single view of unassigned lines, open duplicates and waiting receipts.

13. **People, projects and rules can't be renamed, merged or retired.** Typos, two "Ana"s, finished projects and departed housemates stay in every list, so retiring is needed that keeps history intact.

14. **Rules will misfire and are hard to repair.** "tea" matches "steak", an earlier broad rule beats a later specific one, rules can't split or be edited, and undoing one leaves its assignments in place.

15. **Returns don't match how shops behave.** Whole-receipt or multi-item returns, partial quantities, exchanges, store credit, restocking fees, order-wide refunds and returns of shared lines are slow, ambiguous or impossible to record.

16. **Gifts raise privacy and recipient problems.** Recipients can see their surprises in `gift-year`, lists and search, outside recipients such as grandparents clutter `totals`, and a fully returned gift still shows as a gift of 0.00.

17. **Foreign purchases never meet home money.** There is no charged amount, exchange rate or fee, so a holiday or project spread across currencies has no single total.

18. **The original receipt can't be retrieved later.** For returns, warranties and disputes, consider keeping the text or image with the purchase, plus a note and return-by or warranty dates.

19. **There is no readable export.** A CSV for spreadsheets or tax time, usable without the engine, is a different need from backup.

20. **Recurring costs must be retyped.** Rent, subscriptions and utilities shouldn't need entering by hand every month.
