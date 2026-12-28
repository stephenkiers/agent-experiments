1. How should the $2.97 tax and $10.19 tip on the diner bill go in, given a purchase's total is only the sum of its lines: as their own lines (assigned to whom?), or spread across the food in proportion? I'd enter them as separate lines so the total is $66.80.
2. Who are Guest 01 and Guest 02, and should each guest's items be assigned to that person? Is anything shared, a gift, or for a project?
3. Should the two slips be one purchase of $66.80, with merchant "Maple Diner" and date 2026-11-15? The store number is written two ways and the times differ (11:42 vs 10:44), so please confirm they are the same visit.
4. Are the indented rows (the N/C items, whipped topping and Cinnamon Pancakes at $3.98) separate lines or part of the dish above? Should the $0.00 rows such as "No Beverage" be kept at all?
5. Will you type this bill in with `purchase-add`, or do you expect a new reader for this diner's layout (which would work on its text, not a photo)?
6. In T9, what should happen to stored amounts that don't fit their currency's new decimals, such as `"12.50"` JPY or a return or waiting receipt like it? They can't both keep their value and print with no decimals.
7. Should backups made before T9, or before any other later ticket, still restore on the newer engine?
8. If the original of a suspected duplicate is undone or removed, what should the later copy's `duplicate_of` become: `null`, the next earliest match, or unchanged?
9. When a purchase is redone, or added while its look-alike is undone, should duplicate flags be recalculated or stay as first set? Should an undone purchase's open case be hidden from `duplicate-list`?
10. Can you still change an undone purchase (assign, split, gift, return) or resolve it as a duplicate, or should those be `conflict`?
11. If a return is undone and the amount is then returned again, should `redo` of the first one fail with `conflict` because the line would be over-returned?
12. After `duplicate-resolve` with `keep:false`, should `purchase-get` and commands using its line or return ids answer `not_found`? Can `undo` or `redo` ever bring it back?
13. Should a fully returned gift still appear in `gift-year` and `gift-person`, with `"0.00"` and counted?
14. Does a `line-split` with only one part count towards `rule-suggest`, since it has one share but was made by a split?
15. Are zero amounts valid for purchase lines and for parts of a split by `amount`?