1. **Removed duplicates vs. undo:** Is a purchase removed with `keep:false` gone for good, so that `purchase-get`, `line-assign`, `return-add`, `undo` and `redo` on it or its lines give `not_found`? Or is it a kind of undone purchase (and if so, what do `include_undone` and `undo-list` show)?

2. **Undone originals and duplicates:** When the earliest matching purchase is undone, should later purchases' `duplicate_of` and the open cases be cleared, repointed to the next earliest, or left as they are? Should `redo` restore them, and can a redone purchase ever newly become a duplicate?

3. **Operations on undone things:** Should `line-assign`, `line-split`, `gift-mark`, `gift-unmark`, `return-add` and `duplicate-resolve` on an undone purchase, or `undo` of a return on one, fail with `conflict`, or be allowed?

4. **Redo conflicts:** If a return is undone, its amount is returned again, and then someone redoes the first return, I assume that is `conflict`. Is that right, even though redo is otherwise meant to always put things back?

5. **Returns and later splits:** If a line is reassigned or re-split after a return, should the return be apportioned over the new shares (computed from current shares, one return at a time in the order added)?

6. **Returns in other views:** Do `purchase-search` (`min_total`, `max_total`), `purchase-count` sums and duplicate detection use the original total rather than the total less returns? I assume original.

7. **Gifts and undone or removed purchases:** Should `gift-year` and `gift-person` exclude undone purchases, and does a fully returned gift still appear and count with amount zero?

8. **Old data with invalid decimals:** Before T9, `JPY` amounts like `"10.50"` and `KWD` amounts with two decimals could be stored. "Keep their value" can't be met for a fractional yen with zero decimals, so should those be printed with the extra decimals, rounded, or rejected at migration?

9. **Old splits, shares and returns in JPY/KWD:** Should shares already computed at two decimals stay as stored, or be recalculated in the new smallest unit? Keeping `JPY` amounts such as `"3.34"` conflicts with printing zero decimals.

10. **Old backups:** Must `restore` accept backup files written before T9 (or before any later change), including ones holding amounts that are no longer valid?

11. **Waiting receipts:** If a receipt's text is bad or breaks a purchase rule but its reader is down, it waits and later fails. When it is read on retry, should rules and duplicate checks apply as of the retry, with "order added" being the retry time?

12. **Retry and unknown reader names:** Should a `receipt-read` with an unknown reader name and a missing file give `invalid_input` or `not_found`? And are unrecognised names in `READERS_DOWN` simply ignored?

13. **Rules naming the same text:** Does "no rule that exists fits that description" in `rule-suggest` ignore undone rules, and does a redone rule regain its original place in the earliest-added order? I assume yes to both.

14. **What counts as "by hand":** For `rule-suggest`, does a line that was assigned by hand and later fully returned, or marked as a gift, still count? I assume yes.

15. **Totals and `purchase-search` by person:** Should a fully returned line still match the `person`, `project` and `unassigned` filters? I assume yes, since shares are unchanged.

16. **Case and space handling:** For merchant comparison, search and rule matching, is simple Unicode lowercasing enough (so "É" matches "é", with no accent folding), and should stored names and descriptions keep their surrounding spaces exactly as typed?

17. **Concurrency:** Can several `./bin/engine` processes run against the database at once? If so, limits such as "returns never exceed the line amount" and duplicate detection need locking.

18. **Upper limits:** What is the largest amount, quantity or split value you need to support? I plan to use exact integer arithmetic with no floating point, and to reject absurdly large values as `invalid_input`.

19. **Migration of existing databases:** Must each ticket's `migrate` upgrade a database filled by the previous version, deriving new fields such as `reason` (`by hand` for existing assignments), `duplicate_of` and `reader`? Or is each ticket only tested on a fresh database?