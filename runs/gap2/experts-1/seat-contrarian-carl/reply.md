1. **There's no way to fix a mistake.** A wrong amount, date, merchant or currency means undoing and retyping the purchase, which loses its assignments, splits, returns and gift marks, so add `purchase-edit` and line add, edit and remove.

2. **T9 says old amounts keep their value, but what about a stored JPY `"1200.50"` or a two-decimal KWD split?** Decide whether migration rounds, refuses or flags these, including ones arriving from old backups or waiting receipts, because zero decimals can't print them.

3. **Real receipts have tax, discounts, coupons, deposits, tips and rounding.** With no negative or adjustment lines and no check of `plain` receipts against the amount actually paid, household totals will quietly disagree with the bank.

4. **`totals` covers all time.** The first household questions will be "what did we spend in March, per person?" and "how does that compare with February?", so it needs date ranges, and a decision on whether a return counts in its own month or the purchase's.

5. **Nobody records who paid.** Other shared-expense tools are built around who owes whom and settling up, so ask whether that's wanted before the data piles up without a payer.

6. **Undo, returns and duplicates collide in unspecified ways.** What happens if you return, split, gift or resolve something on an undone purchase, or undo the original that an open duplicate points to? And `keep:false` appears to be the one removal nobody can take back.

7. **Duplicate detection will miss and misfire.** Two identical coffees in a day get flagged, while the same receipt typed as "Corner Mkt" or dated a day off slips through; the same file can also sit in the waiting queue twice, with no command to cancel it.

8. **People and projects can never be renamed, merged, archived or removed.** A typo, a second "Ana", a finished kitchen or a departed flatmate stays in every list forever.

9. **One broad rule can silently misfile a lot.** "tea" matches "steak", and undoing the rule leaves its assignments in place, so offer a preview, whole-word matching, rule editing and a way to revert everything one rule assigned.

10. **Two people, or one retried command, will hit this at once.** Say what stops concurrent returns exceeding a line, two `receipt-retry` runs adding a purchase twice, or a timed-out `purchase-add` being entered again.

11. **The backup is the household's safety net, yet writing over it can destroy the only good copy if the write fails halfway.** Require an atomic replace, a format version that later engines can still restore, and a plain export such as CSV that is usable without the engine.

12. **Foreign purchases never meet home money.** A card charges the household in its own currency, but there's no charged amount or exchange rate, so a holiday or a project spread across currencies has no single total.