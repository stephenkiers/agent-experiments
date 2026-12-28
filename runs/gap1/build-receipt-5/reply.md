1. How should the $2.97 tax and $10.19 tip on the diner bill be recorded so the purchase totals the $66.80 paid: as their own lines (for whom?), or spread over the food lines in proportion?
2. Are the two slips one purchase of $66.80 in USD, entered once under one merchant name (`#0319` and `319` differ) and dated 2026-11-15 despite the different printed times?
3. Who are Guest 01 and Guest 02, and should each guest's items, and their part of tax and tip, be for that person? Is any of the meal for a project, shared, or a gift?
4. Should the indented rows and $0.00 items be separate lines or folded into the item above? In particular, is "Cinnamon Pancakes 3 … 3.98" its own line, and is the "3" a quantity or part of the name?
5. Do you expect to type this bill in with `purchase-add`, or should a reader handle this layout, including combining the itemised bill with the card slip?
6. T9 says earlier amounts keep their value, but a stored `JPY` or `KRW` amount such as `"1200.50"` can't be written with no decimals. Should it be rounded (how, keeping line and share sums exact), kept and printed with decimals, or block the migration?
7. When a split line has several returns, should each return be apportioned and rounded on its own, or the combined returned amount apportioned once? Rounding each one can take more from a share than it holds.
8. If a line is re-split or reassigned after a return, should the existing returns simply be re-apportioned over the new shares?
9. When the original of a duplicate is removed or undone, what should later copies' `duplicate_of` and open cases show: `null`, or the next earliest matching purchase? Does `redo` restore the old link?
10. Should an undone purchase still accept changes such as `line-assign`, `line-split`, `return-add` or `gift-mark`, or should those be `conflict`?
11. If a return is undone, a new return uses up the freed amount, and the old one is then redone, should `redo` fail with `conflict`?
12. After `duplicate-resolve` with `keep:false`, should `purchase-get` and commands on that purchase's lines or returns answer `not_found`? Can `undo` or `redo` touch it?
13. Should a purchase that is undone while it is an open duplicate case still appear in `duplicate-list` or be resolvable?
14. Must backups made before T9 still restore afterwards, including ones holding decimals for yen or won?
15. For `rule-suggest`, does a `line-split` with only one part count as "wholly" for that target, or is it excluded as a split line?
16. Should a gift whose line has been fully returned still appear in `gift-year` and `gift-person` with a zero amount and be counted?