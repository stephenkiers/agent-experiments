1. **Receipts don't add up from item lines:** Tax, tips, delivery fees, coupons, loyalty and basket discounts, bottle deposits and rounding have no place, and negative lines aren't allowed, so totals won't match what was paid and receipts may be rejected. Decide how these are entered and whether they are shared across lines and people.

2. **Mistakes can't be edited:** A wrong merchant, date, amount, quantity, currency, description or missed line means undoing and re-entering, which loses splits, gift marks, returns and reasons. Purchases need correcting in place, keeping old values as ADR 0005 requires.

3. **No payer or settling up:** The tool records who an item is for, but not who paid, with which card or account, or who owes whom. Ask whether payers, paybacks, balances and refund recipients are wanted or explicitly out, and whether "for" means who consumed it or who bears the cost.

4. **T9 conflicts with existing yen and dinar data:** A stored JPY amount such as `"1200.50"` can't both keep its value and print with no decimals. Decide what happens to such purchases, their shares and returns, and to old backups.

5. **No view of spending over time or by kind:** `totals` has no date range and there are no spending categories, monthly summaries or budgets, so "what did we spend on food in March?" can't be answered.

6. **Daily use may be unworkable:** Hand-typed JSON with opaque IDs and unspecified error wording may stop people, especially other household members, from using it. Ask who will enter purchases and where, and consider name-based input, clear errors and a worklist of unassigned lines.

7. **Getting receipts in:** Paper, emailed, photo or PDF receipts and bank or card data have no route into the accepted text layouts, and retyping them defeats receipt reading. Ask which shops and formats the household actually has.

8. **Duplicate detection misses and false alarms:** Different shop spellings, a date one day off or a slightly different total slip through, while two identical coffees are flagged. People need looser matching or merchant aliases, visible open cases, side-by-side comparison and a way to flag or merge duplicates themselves.

9. **Duplicate removal and undo are unclear:** A mistaken `keep:false` appears permanent, taking any splits or gift marks with it. Define how it can be reversed, and what happens to open cases and copies when the original is undone or redone.

10. **Rules assign the wrong things:** `oat` matches "coat" and "goat cheese", and rules can't be edited, reordered, limited to a shop or made to split. People need to preview a rule and bulk-reverse its assignments, which undoing the rule doesn't do.

11. **Returns don't match real life:** There are no returned quantities, exchanges, store credit or price adjustments, and refunds or re-splits can charge the wrong person. Decide whether a late refund changes past periods and gift years or counts when it happened.

12. **People, projects and rules pile up:** People and projects can't be renamed, merged, archived or removed, so typos, duplicate names, finished projects and departed members stay forever.

13. **Waiting and failed receipts:** The queue can't be viewed, cancelled or deduplicated, so retries or hand entry can create extra copies. A failed receipt leaves only an ID, with no clue which one to re-enter or why.

14. **Backups are fragile:** `backup` silently overwrites the existing file, so a failed write could destroy the only good copy. Ask about automatic and versioned backups, privacy, previewing contents, and restoring into newer engines or non-empty databases.

15. **Gift surprises are exposed:** Recipients can see their presents through `gift-year`, search or `purchase-list`. Ask whether gifts must be hidden from them.

16. **Foreign purchases lack a home-currency value:** The amount or rate actually charged to the card can't be recorded, so trip spending, settling up and gift totals stay split by currency.

17. **No export or bank matching:** There is no CSV or spreadsheet export for taxes, analysis or leaving the tool, and no way to reconcile with bank statements.

18. **Several people, one database:** Simultaneous or retried commands could add a purchase twice or let returns exceed a line. Nothing records who entered or changed anything.

19. **Return, warranty and proof of purchase:** There are no return-by or warranty dates and no stored original receipt.

20. **Gift recipients and planning:** A relative outside the home must be added as a "person", cluttering `totals`. Ask too about gift ideas, budgets per recipient, and purchases made in December for January birthdays.
