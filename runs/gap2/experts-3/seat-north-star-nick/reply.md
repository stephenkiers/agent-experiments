1. **Receipts that don't add up to their items:** tax on top, coupons, loyalty discounts, tips, delivery fees, bottle deposits and rounding have nowhere to go, since no ticket provides for negative or receipt-level lines. Should these be spread across the lines (and so across who they're for), or kept separate, so that `total` matches what was actually paid?

2. **Correcting mistakes:** a wrong date, amount, description or quantity, or a missed line, can only be fixed by undoing the purchase and entering it again, which loses its splits, gift marks and returns. Editing needs a ticket, with old values kept as ADR 0005 requires.

3. **Who paid, and who owes whom:** the engine records who an item was for but not who bought it or with which card or account. Households and other splitting tools usually need balances and "settle up", so is that intended, or explicitly out?

4. **Spending over a period:** `totals` covers all time, so "what did we spend in March, on the kitchen or on Ana?" has no answer. Expect date ranges, monthly views, spending categories apart from person or project, and perhaps budgets.

5. **Managing people and projects:** nothing renames, merges, removes or closes them, so a typo, a duplicate "Ana", a finished kitchen or someone moving out stays in every list for good.

6. **Everyday use:** ADR 0001 says what a person sees and uses is part of the product, yet every action here is hand-typed JSON with opaque ids, and receipts must already be text files. Which ticket gets a paper or emailed receipt in, and lets someone quickly work through unassigned lines?

7. **Waiting receipts can't be dropped:** if someone types one in by hand during an outage, or runs `receipt-read` twice, `receipt-retry` adds extra copies. They need a way to see, discard and deduplicate the queue.

8. **Duplicates that slip through:** "Corner Market" and "CORNER MKT #12", a date a day off, or a hand-typed total without the tax won't match. Should matching be looser, and can a person flag or merge two purchases themselves, keeping the better-assigned one?

9. **Rules that go wrong:** `oat` also fits "coat", rules can't be edited, reordered, limited to a shop or made to split, and undoing a bad rule leaves all its assignments in place. People will want to preview a rule and reverse what it did.

10. **Gift surprises:** in a shared household, the recipient can see their own present through `gift-year`, search or `purchase-list`. Is secrecy needed, and more broadly, does it matter who is using the tool or who made a change?

11. **Money that comes back differently:** store credit, exchanges, price adjustments and late refunds don't fit a simple return, and a return next year silently changes last year's gift totals. Should past periods move, or should the refund count when it happened?

12. **Foreign purchases and getting data out:** a holiday purchase in yen is charged to the card in the home currency, but only the yen is recorded and nothing combines currencies. There is also no CSV export or bank-statement matching, only an engine-specific backup.