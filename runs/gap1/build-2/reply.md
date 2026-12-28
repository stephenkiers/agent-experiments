1. T9 says stored amounts keep their value, but what should happen to existing data that the new precision can't show, such as `"12.50"` in `JPY`, including its shares and returns? Should it be rounded, kept and printed with extra decimals, or something else, and must backups made before T9 still restore?
2. When a purchase that others are `duplicate_of` is removed or undone, should those copies point to the next earliest match, become `null`, or stay as they are? Should an undone copy stay in `duplicate-list`, and can it be resolved?
3. May `line-assign`, `line-split`, `return-add`, `gift-mark`, `gift-unmark` or `duplicate-resolve` act on an undone purchase or its lines? If not, is the error `conflict` or `not_found`?
4. If an undone return's amount has since been returned again, should `redo` of it fail with `conflict` so returns never exceed the line amount?
5. For several returns on a split line, should each return be divided and rounded on its own, or should their sum be divided once? The two can give people different totals by a cent.
6. Can commands run at the same time against one database, for example two `return-add` on one line or two `receipt-retry`? If so, I would make sure limits still hold and no receipt is added twice.
7. Is a purchase removed by `duplicate-resolve` gone entirely, so that `purchase-get`, `undo` and commands on its lines give `not_found`? Or can it still be read or brought back?
8. Can a return be undone or redone while its purchase is undone, and should `undo-list` then show both separately?
9. Should a fully returned gift still appear in `gift-year` and `gift-person`, with a zero amount and included in `count`?
10. Should a waiting receipt's rules and duplicate check be applied as of the time it is retried, with its place in "order added" also set then? I read the contract that way.
11. Is there an upper limit on amounts, quantities and split values that I must support? This decides whether ordinary number types are safe or arbitrary precision is needed.
12. Are zero-amount lines such as `"0.00"` allowed, and may a return be dated before its purchase?
13. Should spaces at the ends of names, merchants, descriptions and rule `match` text be stored and matched as typed? For example, should `" milk "` as a rule match only where those spaces occur?