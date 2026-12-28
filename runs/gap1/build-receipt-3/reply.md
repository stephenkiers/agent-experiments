1. The bill has $2.97 tax and a $10.19 tip on top of $53.64 of items, but a purchase total is only the sum of its lines. Should the purchase come to $66.80, with tax and tip as their own lines or spread across the items (in proportion or equally), or should they be left out?
2. Who are Guest 01 and Guest 02, and who is each item for? Is either guest's food a gift, or should any of it go to a project or be shared?
3. Are the two slips definitely one purchase, to be entered once with merchant "Maple Diner", date 2026-11-15 and currency USD? Their times differ (11:42 and 10:44) and they write the store number differently.
4. Should the modifiers (eggs, bacon, buttermilk pancakes, French toast, whipped topping) and the $0.00 "No Beverage" lines be recorded? I would fold modifiers into their parent item, drop the zero lines, and keep the $3.98 Cinnamon Pancakes as its own line.
5. Neither reader understands this bill's layout. Is typing it in with `purchase-add` enough, or do you want a new reader for it, including a way to combine it with the card slip?
6. T9 says stored amounts keep their value, but earlier versions could store something like `"1200.50"` JPY or a third-decimal-free KWD amount. How should a JPY amount with a non-zero fraction be printed and counted: keep the fraction, round it, or refuse the upgrade?
7. If a return is undone, its amount is returned again by a new return, and then the first is redone, the line would be over-returned. Should that `redo` fail with `conflict`?
8. For several returns on a split line, should each return be apportioned separately, or the line's total returned amount be apportioned once? Separate rounding can take more from a share than it holds.
9. If a line with returns is re-split or reassigned, should the existing returns follow the new shares? I assume yes.
10. When the original of a duplicate is undone or removed, what should the copies' `duplicate_of` show, and do they stay in the open cases? And should `redo` restore the earlier links exactly?
11. Can a purchase removed with `keep:false` be read, changed or brought back by id, or should every command treat it as `not_found`?
12. Should commands that change an undone purchase or its lines (`line-assign`, `line-split`, `return-add`, gift marking, `duplicate-resolve`) be refused with `conflict`?
13. Should a gift that has been fully returned still appear in `gift-year` and count towards `count`, with amount `"0.00"`?
14. When `receipt-retry` adds a waiting receipt, does its place in "order added" come from the retry or from the original `receipt-read`? This affects listing order and which purchase counts as the duplicate.
15. Should a receipt that cannot be parsed be rejected as `invalid_input` when first read while its reader is down, or always be kept waiting until retry? I assume it is kept, since a down reader cannot check it.
16. Is a line amount of zero valid in general? If so, can it be split or gifted?