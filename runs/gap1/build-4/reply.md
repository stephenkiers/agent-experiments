1. When an amount-split line has a return, or any split line is printed after a return, should `shares` stay as originally split, with returns affecting only `totals`? And should each new return be apportioned separately, with its own rounding, or should the line's summed returns be apportioned once? The two can differ by a cent.
2. For T9, "amounts stored before this change keep their value", but what should happen to existing JPY or KRW amounts with a fraction (e.g. `"12.50"`), or to KWD/BHD data: round, reject in `migrate`, or keep and print the extra decimals?
3. Must backups written before T9 (or by any earlier ticket's version) restore into the new engine, and must an existing database be upgraded in place by `migrate`?
4. Should `min_total` and `max_total` compare against the original `total`, ignoring returns? And should `purchase-count` sums also ignore returns?
5. Do search and count filters such as `person`, `project` and `unassigned` consider lines that have been fully returned, and does `gift-year` include a fully returned gift with amount zero and count it?
6. When the earliest matching original of a duplicate is undone or removed, should later copies' `duplicate_of` be repointed to the next earliest match, cleared, or left as is?
7. Is `duplicate_of` fixed at the time of adding, or recomputed after `undo`/`redo`? For example, if a copy is added while the original is undone and the original is then redone, should either be flagged?
8. Does a purchase resolved with `keep:true` remain eligible to be what later purchases are a copy of, and does "earlier" always mean order added rather than purchase date?
9. Can a purchase removed with `keep:false` still be fetched by `purchase-get`, or targeted by `line-assign`, `return-add`, `undo` and so on? I'd assume all of these give `not_found`.
10. On an undone purchase, should commands that change its lines or returns (`line-assign`, `line-split`, `return-add`, `gift-mark`, `undo`/`redo` of its returns, `duplicate-resolve`) be refused with `conflict` or allowed?
11. If a return is undone, its amount is used by a new return, and the first is then redone past the line amount, should `redo` fail with `conflict`?
12. Does undoing a rule leave the line's `reason` naming that rule, and does `rule-suggest` treat lines assigned by hand through a one-part `line-split` the same as `line-assign`?
13. Should `person` and `project` filters and `totals` treat a share of zero (e.g. `"0.01"` split 1:1) as that line having a share for them? I'd assume yes.
14. For `receipt-retry`, what happens to a waiting receipt that reads fine but now fails for another reason? And should the added purchase's order be the retry time (my assumption)?
15. When a reader is down, should a file with unreadable or malformed content still be queued, and may `receipt-read` of the same file queue it twice? I'd assume yes to both.
16. In receipt files, how should parsing handle ambiguities: a description containing ` = ` or `|`, a line with quantity omitted, header order, and whether a `columns` receipt with no item lines is invalid?
17. Should text matching (merchant duplicates, rules, search, suggestion grouping) use Unicode-aware case folding, and does "spaces" mean all whitespace?
18. May `restore` run on a database holding only waiting receipts, rules or people? I'd read "holds anything" as any stored record at all, so no.
19. What limits apply to amounts and quantities, and may a line amount be zero? I'd assume zero is allowed and use exact integer arithmetic with no practical upper limit.
20. Can commands run concurrently against the same database, so that limits such as total returns must hold under simultaneous calls?