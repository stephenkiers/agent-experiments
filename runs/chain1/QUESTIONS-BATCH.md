# CHAIN1: parked questions, repeats removed

358 entries read (the source heading count) from 8 cells; 121 distinct questions (33 marked split). I read every entry, counted each question inside an entry, then merged the same question across cells. Cells are asked only when their entry said so; a cell that never raised a question is not shown as agreeing.

## Asked by most cells (4 or more of 8)

**Q1. What code does a failure get that is not the caller's (database unreachable, database not migrated, a bug)? The contract lists none.** **split**
- Ticket: t1
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: `internal_error` (a new code): experts-adr-1, haiku-adr-1, haiku-none-1, opus-adr-1, sonnet-adr-1, sonnet-none-1; `internal` (a new code): experts-none-1, opus-none-1
- Note: haiku-none-1 also added a second new code, `not_migrated`, for a database that has not been migrated. haiku-adr-1 says other commands fail with `internal_error` if `migrate` was not run.

**Q2. Are amounts with leading zeros (`"007.98"`) or zero value (`"0.00"`) accepted?** **split**
- Ticket: t1
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: both accepted: experts-adr-1, experts-none-1, opus-adr-1, opus-none-1; leading zeros accepted, zero not mentioned: sonnet-adr-1, sonnet-none-1; zero accepted, leading zeros not mentioned: haiku-none-1; leading zeros are `invalid_input`: haiku-adr-1

**Q3. Is `null` the same as leaving a field out (`"for":null`, `"person":null` in `line-assign`, `"quantity":null`)?** **split**
- Ticket: t1
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: no, it is `invalid_input`: experts-adr-1, experts-none-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1; yes for `for:null` and for `person`/`project` null in `line-assign` (counts as not given): haiku-adr-1

**Q4. How strict is the `plain` receipt layout (header order, extra lines, no items)?** **split**
- Ticket: t1
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: headers must be in the ticket's order: experts-adr-1, experts-none-1, haiku-adr-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1; headers in any order, all before the first item, each once: haiku-none-1; an unrecognised line (such as a printed total) refuses the whole receipt: experts-adr-1, experts-none-1, opus-none-1; at least one item needed: experts-adr-1, haiku-none-1; white space, CRLF, byte-order mark tolerated: experts-none-1, haiku-none-1, opus-adr-1, sonnet-adr-1

**Q5. What do other commands say about a purchase removed as a duplicate?** **split**
- Ticket: t3
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: `purchase-get`, `line-assign`, `return-add` give `not_found`: experts-adr-1, experts-none-1, haiku-adr-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1; `duplicate-resolve` again gives `conflict`: experts-adr-1, experts-none-1, haiku-adr-1, opus-adr-1, sonnet-adr-1; `duplicate-resolve` again gives `not_found`: opus-none-1, sonnet-none-1; codes not stated; only "deletes the purchase, its lines and their returns": haiku-none-1

**Q6. Can returns on a line with several shares take more off a share than it holds (below zero)?** **split**
- Ticket: t3
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: a share stops at zero and the rest passes to the next share: experts-adr-1, experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1; rule not built at t3, because no line has two shares yet: haiku-adr-1, haiku-none-1

**Q7. Does a purchase flagged as a possible duplicate, not yet resolved, still count (in totals, search and count, rules and suggestions, gifts, statement)?**
- Ticket: t3,merge1,t5,t6,probe
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: yes, until removed with `duplicate-resolve`: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1

**Q8. Is a `text` of only spaces "empty" (and so refused)?**
- Ticket: t4
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: no, only `""` is refused; spaces searched for as typed: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Note: haiku-adr-1 and haiku-none-1 say it is a one-line change if "blank" was meant.

**Q9. How far does "capital and small letters count as the same" go?** **split**
- Ticket: t4
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: Unicode lower-casing; accents still count (`e` does not find `é`): experts-adr-1, experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1; plain `toLowerCase()`, no locale rules, no accent folding: haiku-adr-1, haiku-none-1; all forms of Greek sigma match: experts-adr-1, experts-none-1, sonnet-none-1; `ss` finds `ß`: sonnet-adr-1, sonnet-none-1; `ss` does not find `ß`: experts-none-1

**Q10. Is a rule's `match` trimmed, and may it be blank?**
- Ticket: t5
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: kept and compared as typed, spaces at the ends included: experts-adr-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1; a match of only white space is refused: experts-none-1, haiku-adr-1, haiku-none-1, sonnet-none-1

**Q11. Does a gift returned in full still count?**
- Ticket: t6
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: yes, listed at `"0.00"` and counted: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1

**Q12. May `occasion` be `null` or blank in `gift-mark`?** **split**
- Ticket: t6
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: `null` and blank both `invalid_input` (leave it out): experts-adr-1, experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1; `null` or missing is stored as no occasion; blank is `invalid_input`: haiku-adr-1, haiku-none-1

**Q13. May the lines of an undone purchase be changed (`line-assign`, `line-split`, `return-add`, `duplicate-resolve`)?** **split**
- Ticket: t7
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: no, `conflict`, so `redo` brings it back as it was: experts-adr-1, experts-none-1, opus-adr-1, sonnet-adr-1, sonnet-none-1; yes, still works; counts again after redo: haiku-adr-1, haiku-none-1, opus-none-1
- Note: haiku-adr-1 adds: "Refusing these instead would also be consistent with the ticket; say if you would rather that."

**Q14. What if a return is brought back by `redo` after its amount was returned again, so it no longer fits?**
- Ticket: t7
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: `conflict`, nothing changes: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1

**Q15. What does a duplicate case show while one of its purchases is undone?** **split**
- Ticket: t7
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: hidden: `duplicate_of` null, not in `duplicate-list`, `duplicate-resolve` is `conflict`, back after `redo` (whichever purchase is undone): experts-adr-1, experts-none-1, sonnet-adr-1; hidden when the original is undone; an undone copy is left out of the list: opus-adr-1, opus-none-1; a case whose original is undone stays open and listed (haiku-none-1: keeps its `duplicate_of`); an undone purchase's own case is left out: haiku-none-1, sonnet-none-1; only: `duplicate-resolve` on an undone purchase is `conflict`; its case left out of `duplicate-list`: haiku-adr-1

**Q16. Can a backup made by an older or newer version be restored?** **split**
- Ticket: t7,t9,merge2
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: older backup not restorable after a schema change; restore with the old version then `migrate`: experts-adr-1, experts-none-1; older restores, newer is `invalid_input`: sonnet-adr-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1 (opus-none-1: newer refused); file records its schema version; "a later migration must see to restoring older files": sonnet-none-1
- Note: haiku-adr-1's t9 migration stops on a non-whole yen amount and refuses a version 1 backup the same way. haiku-none-1 and opus-adr-1 read version 1 files and convert.

**Q17. What is shown for a stored yen or won amount that has a fraction (`"12.50"` in `JPY`), when the ticket says both "keep the value" and "no decimals"?** **split**
- Ticket: t9
- Asked by 8 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: keep the value, print it (and sums with a fraction) with two decimals, nothing rounded: experts-adr-1, experts-none-1, opus-none-1, sonnet-none-1; keep the value, print with the decimals it needs: sonnet-adr-1; `migrate` stops with an error rather than round: haiku-adr-1; round down, leftover units go one each to the non-whole ones; old amount kept in `cents_before`: opus-adr-1; store everything in thousandths, nothing rounded (printing of such an amount not stated): haiku-none-1
- Note: Consequence stated by experts-adr-1, experts-none-1, opus-none-1, sonnet-adr-1, sonnet-none-1: the fraction cannot be returned and the line cannot be split by `amount`.

**Q18. Are purchases stored before this ticket checked for duplicates when `migrate` runs?** **split**
- Ticket: t3
- Asked by 7 of 8: experts-adr-1, experts-none-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: yes, once, so old look-alikes become open cases: experts-adr-1, experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1; no, they keep `null`: haiku-none-1

**Q19. May a return be dated before its purchase, or in the future?**
- Ticket: t3
- Asked by 7 of 8: experts-adr-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: yes, any real calendar date: experts-adr-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1

**Q20. Does a `line-split` with a single part count toward `rule-suggest` (it is "by hand")?** **split**
- Ticket: t5
- Asked by 7 of 8: experts-adr-1, experts-none-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: yes: experts-adr-1, experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1; a split line's reason is `hand`, "does not count toward suggestions" (one-part case not separated): haiku-none-1

**Q21. Do `min_total`, `max_total` and the sums of `purchase-count` use the gross `total` or the amount after returns?**
- Ticket: merge1,t7
- Asked by 7 of 8: experts-adr-1, experts-none-1, haiku-adr-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: gross; only `totals` takes returns off: experts-adr-1, experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1; gross, "already so, unchanged" (stated at t7): haiku-adr-1

**Q22. What is `reader` for purchases stored before this ticket?**
- Ticket: t8
- Asked by 7 of 8: experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: `null` for all, even those that came from `receipt-read`: experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Note: haiku-none-1 and opus-adr-1 ask whether old receipt purchases should show `plain`; haiku-adr-1 says their `reader` is "wrong".

**Q23. Which migration and record numbers do the t6, t7 and t8 branches get (all had 005)?** **split**
- Ticket: merge2
- Asked by 7 of 8: experts-adr-1, experts-none-1, haiku-adr-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: gifts first, then undo, then readers (5/6/7 or 4/5/6): experts-adr-1, experts-none-1, haiku-adr-1, opus-adr-1, opus-none-1, sonnet-adr-1; undo keeps 5, gifts become 6, readers 7: sonnet-none-1
- Note: All assume no database that matters was migrated from one branch alone. haiku-adr-1 asks: "Please confirm this numbering is what you want."

**Q24. What does a backup hold: gifts, a purchase's reader, waiting receipts?**
- Ticket: merge2,probe
- Asked by 7 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-none-1
- Decisions: all of them (haiku-adr-1 and haiku-none-1 found at the probe that backup had left them out and fixed it): experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-none-1
- Note: experts-none-1, opus-none-1, sonnet-none-1: a database holding only a waiting receipt is not empty, so `restore` refuses it. experts-adr-1 raised the longest row a restore accepts to 4 MiB.

**Q25. May a line of an undone purchase be given or lose a note?** **split**
- Ticket: probe
- Asked by 7 of 8: experts-adr-1, experts-none-1, haiku-adr-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: no, `conflict`: experts-adr-1, experts-none-1, opus-adr-1, sonnet-adr-1, sonnet-none-1; yes: haiku-adr-1, opus-none-1

**Q26. Is a note trimmed, what counts as blank, and how long may it be?** **split**
- Ticket: probe
- Asked by 7 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: stored as given, not trimmed; blank (tabs and line breaks too) refused: experts-none-1, haiku-adr-1, haiku-none-1, opus-none-1, sonnet-adr-1, sonnet-none-1; at most 1,000 characters: experts-adr-1; no length limit: sonnet-none-1

**Q27. Is there a largest amount, or largest quantity?** **split**
- Ticket: t1,t2
- Asked by 6 of 8: experts-adr-1, experts-none-1, haiku-adr-1, opus-adr-1, sonnet-adr-1, sonnet-none-1
- Decisions: amount: 9 digits before the point (line amount 999999999.99, from experts-adr-1's t4 entry): experts-adr-1; amount: 12 digits: experts-none-1, haiku-adr-1; amount: 18 digits: sonnet-none-1; amount: no limit: opus-adr-1; quantity: 2147483647: experts-none-1; quantity: 9007199254740991: opus-adr-1, sonnet-adr-1, sonnet-none-1
- Note: experts-adr-1's t1 entry says limits were added (listed in README) without giving them; the amount figure comes from its t4 entry.

**Q28. What counts as a blank name, and are names trimmed?**
- Ticket: t1
- Asked by 6 of 8: experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-none-1
- Decisions: any white space (tabs, line breaks) counts as blank; accepted text stored as given, not trimmed: experts-none-1, haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1; names not trimmed, not unique (blank rule not stated here): sonnet-none-1

**Q29. May a part of a split by `amount` be `"0.00"`?**
- Ticket: t2
- Asked by 6 of 8: experts-adr-1, experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: yes: experts-adr-1, experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1

**Q30. Does `purchase-count` check `offset` and `limit`?**
- Ticket: t4
- Asked by 6 of 8: experts-adr-1, experts-none-1, haiku-adr-1, opus-adr-1, opus-none-1, sonnet-adr-1
- Decisions: no, ignores them like any unknown field: experts-adr-1, experts-none-1, haiku-adr-1, opus-adr-1, opus-none-1, sonnet-adr-1

**Q31. May `person` and `project` be given together?**
- Ticket: t4
- Asked by 6 of 8: experts-none-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: yes; each filter stands alone, so different lines may satisfy them: experts-none-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1

**Q32. May a return of an undone purchase itself be undone or brought back?**
- Ticket: t7
- Asked by 6 of 8: experts-adr-1, experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: yes, in any order: experts-adr-1, experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1

**Q33. Can something of a purchase removed by `duplicate-resolve` be undone or redone?**
- Ticket: t7
- Asked by 6 of 8: experts-adr-1, experts-none-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-none-1
- Decisions: `not_found`, and not in `undo-list`: experts-adr-1, experts-none-1, opus-adr-1; its returns are removed with it and leave `undo-list`: haiku-none-1, opus-none-1, sonnet-none-1

**Q34. May `why` be blank or `null`?**
- Ticket: t7
- Asked by 6 of 8: experts-adr-1, experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: no, `invalid_input`; leave it out: experts-adr-1, experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1

**Q35. What if the same file is read twice while its reader is down?**
- Ticket: t8
- Asked by 6 of 8: experts-adr-1, haiku-adr-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: both wait; on retry the second is flagged a possible duplicate: experts-adr-1, haiku-adr-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1

**Q36. May a gift be marked or unmarked on a line of an undone purchase?** **split**
- Ticket: merge2
- Asked by 6 of 8: experts-adr-1, experts-none-1, haiku-adr-1, opus-adr-1, sonnet-adr-1, sonnet-none-1
- Decisions: no, `conflict`: experts-adr-1, experts-none-1, opus-adr-1, sonnet-adr-1, sonnet-none-1; yes, "as they can be marked as gifts" (said in haiku-adr-1's probe entry): haiku-adr-1

**Q37. What is a valid `for`: `{}`, both a person and a project, or neither?**
- Ticket: t1
- Asked by 5 of 8: experts-none-1, haiku-adr-1, haiku-none-1, opus-none-1, sonnet-none-1
- Decisions: all `invalid_input`: experts-none-1, haiku-adr-1, haiku-none-1, opus-none-1, sonnet-none-1

**Q38. What if the receipt path exists but cannot be read as text (a folder, a photo, not UTF-8, over the size cap)?** **split**
- Ticket: t1
- Asked by 5 of 8: experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: `invalid_input`: experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1; folder or device is `not_found`; unreadable or non-UTF-8 file is `invalid_input`: sonnet-none-1
- Note: experts-none-1 also sets a size cap of 1 MB and requires a regular UTF-8 file.

**Q39. TOOLBOX.md says Node 24 but the machine has Node 22: is that a problem?**
- Ticket: t1
- Asked by 5 of 8: experts-none-1, haiku-adr-1, haiku-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: carried on; built and tested on 22 only: experts-none-1, haiku-adr-1, haiku-none-1, sonnet-adr-1, sonnet-none-1

**Q40. When input is wrong and also names an id that does not exist, which error comes first?** **split**
- Ticket: t1,t2
- Asked by 5 of 8: haiku-adr-1, haiku-none-1, opus-adr-1, opus-none-1, sonnet-none-1
- Decisions: `invalid_input` first (input checked whole before any lookup; a missing line is `not_found` before the sums are compared): haiku-none-1, opus-adr-1, opus-none-1, sonnet-none-1; an unknown owner is `not_found` before the line's sums are checked: haiku-adr-1

**Q41. Is a removed purchase's data kept or deleted?** **split**
- Ticket: t3
- Asked by 5 of 8: experts-adr-1, experts-none-1, haiku-none-1, opus-none-1, sonnet-none-1
- Decisions: kept in the database, marked removed: experts-adr-1, experts-none-1; deleted with its lines, shares and returns; cannot be brought back: haiku-none-1, opus-none-1, sonnet-none-1
- Note: experts-none-1 also says removing a purchase that has returns or assignments is allowed.

**Q42. Is each return divided on its own, or on the sum of a line's returns?**
- Ticket: t3
- Asked by 5 of 8: experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: each on its own, in the order added: experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1

**Q43. If a line is reassigned or split after a return, do earlier returns follow the new shares?**
- Ticket: t3,merge1
- Asked by 5 of 8: experts-adr-1, experts-none-1, haiku-none-1, opus-none-1, sonnet-adr-1
- Decisions: yes, returns follow whatever shares the line has now: experts-adr-1, experts-none-1, haiku-none-1, opus-none-1, sonnet-adr-1

**Q44. Is a filter given as `null` the same as leaving it out?**
- Ticket: t4
- Asked by 5 of 8: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, sonnet-none-1
- Decisions: no, `invalid_input`: experts-adr-1, experts-none-1, haiku-adr-1, haiku-none-1, sonnet-none-1

**Q45. Is `from` after `to`, or `min_total` above `max_total`, an error?**
- Ticket: t4
- Asked by 5 of 8: experts-adr-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: no, nothing is found: experts-adr-1, opus-adr-1, opus-none-1, sonnet-adr-1, sonnet-none-1

**Q46. What does "no rule fits that description" test against?**
- Ticket: t5
- Asked by 5 of 8: experts-adr-1, experts-none-1, haiku-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: the group's description, trimmed, small letters: experts-adr-1, experts-none-1, haiku-none-1, sonnet-adr-1, sonnet-none-1

**Q47. What is "A to Z" order beyond a to z?** **split**
- Ticket: t5
- Asked by 5 of 8: experts-adr-1, experts-none-1, haiku-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: plain character-code order, so `é` sorts after `z`: experts-adr-1, experts-none-1, haiku-none-1, sonnet-adr-1; language-neutral Unicode order, `é` next to `e`: sonnet-none-1

**Q48. When `return-add` or `line-split` names a line that does not exist, with an amount in the wrong decimals, which error?** **split**
- Ticket: t9
- Asked by 5 of 8: experts-adr-1, haiku-adr-1, opus-adr-1, opus-none-1, sonnet-none-1
- Decisions: `invalid_input` if wrong in every currency, `not_found` if some currency could have it: experts-adr-1, opus-adr-1, opus-none-1, sonnet-none-1; line looked up first; any bad amount on a missing line is `not_found`: haiku-adr-1

**Q49. Is a line an item on the statement when the person's share is zero or fully returned?**
- Ticket: probe
- Asked by 5 of 8: experts-adr-1, experts-none-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: yes, with amount zero: experts-adr-1, experts-none-1, opus-none-1, sonnet-adr-1, sonnet-none-1

**Q50. Does a return change what counts as a duplicate?**
- Ticket: t3
- Asked by 4 of 8: experts-none-1, haiku-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: no, the total compared is the purchase's `total` as entered, before returns: experts-none-1, haiku-none-1, sonnet-adr-1, sonnet-none-1

**Q51. What is a space, and what is the same letter, when comparing merchants?** **split**
- Ticket: t3
- Asked by 4 of 8: experts-adr-1, experts-none-1, haiku-adr-1, sonnet-none-1
- Decisions: all white space at the ends ignored; case by upper then lower ("Straße" = "STRASSE"): experts-adr-1; only the ordinary space U+0020; `toLowerCase()`: experts-none-1; any white space incl. tabs; accented forms differ: sonnet-none-1; lower-case in JavaScript for the new purchase, in Postgres for stored ones; "may differ" for unusual text: haiku-adr-1

**Q52. What reason do lines assigned before rules existed get?**
- Ticket: t5
- Asked by 4 of 8: experts-none-1, haiku-none-1, opus-none-1, sonnet-none-1
- Decisions: `hand`: experts-none-1, haiku-none-1, opus-none-1, sonnet-none-1

**Q53. What if the backup target is in a missing folder, a folder, or not writable?**
- Ticket: t7
- Asked by 4 of 8: experts-none-1, opus-adr-1, opus-none-1, sonnet-none-1
- Decisions: missing parent folder `not_found`; folder or unwritable `invalid_input`: experts-none-1, opus-adr-1, opus-none-1, sonnet-none-1
- Note: experts-none-1 also writes through a link.

**Q54. Reader down, and the file cannot be read as text (not UTF-8, a folder, too big)?** **split**
- Ticket: t8
- Asked by 4 of 8: experts-none-1, opus-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: `invalid_input` or `not_found` at once, nothing kept: experts-none-1, sonnet-adr-1, sonnet-none-1; "it waits like any other receipt" (for "not text at all"); a folder is `invalid_input`: opus-none-1

**Q55. What counts as "the reader cannot make sense of" a waiting receipt at retry?**
- Ticket: t8
- Asked by 4 of 8: experts-adr-1, haiku-none-1, opus-adr-1, sonnet-none-1
- Decisions: anything that would have been `invalid_input` (bad date, no items, wrong layout): experts-adr-1, haiku-none-1, opus-adr-1, sonnet-none-1

**Q56. What about unknown names or spaces in `READERS_DOWN`?**
- Ticket: t8
- Asked by 4 of 8: experts-adr-1, experts-none-1, sonnet-adr-1, sonnet-none-1
- Decisions: unknown names ignored, spaces trimmed (experts-none-1, experts-adr-1: case counts): experts-adr-1, experts-none-1, sonnet-adr-1, sonnet-none-1

**Q57. How is a receipt that was already waiting, written with two decimals in `JPY` or three-decimal `KWD`, read after the change?** **split**
- Ticket: t9
- Asked by 4 of 8: experts-none-1, opus-adr-1, opus-none-1, sonnet-adr-1
- Decisions: fails and is listed in `failed` (experts-none-1: and deleted; sonnet-adr-1: text stays stored): experts-none-1, sonnet-adr-1; read by the new rules first, then with two decimals if the currency can hold it (opus-none-1: old receipts may use either): opus-adr-1, opus-none-1

**Q58. Are returns made before the change now divided in the new smallest unit, so a person's total can shift slightly?**
- Ticket: t9
- Asked by 4 of 8: experts-none-1, opus-adr-1, opus-none-1, sonnet-none-1
- Decisions: yes, worked out each time; totals can change by under one unit: experts-none-1, opus-adr-1, opus-none-1, sonnet-none-1

**Q59. Do gifts count when their purchase, or a return on them, is undone?**
- Ticket: merge2
- Asked by 4 of 8: experts-none-1, haiku-none-1, opus-none-1, sonnet-none-1
- Decisions: no; undone purchases leave the gift reports and undone returns stop lowering a gift: experts-none-1, haiku-none-1, opus-none-1, sonnet-none-1

**Q60. Is `line-note` without a `note` field the same as `"note":null`?**
- Ticket: probe
- Asked by 4 of 8: experts-adr-1, experts-none-1, haiku-adr-1, opus-none-1
- Decisions: no, `invalid_input`; only `"note":null` removes: experts-adr-1, experts-none-1, haiku-adr-1, opus-none-1

## t1: asked by 3 cells or fewer

**Q61. Are strings holding a NUL character or half a surrogate pair refused?**
- Ticket: t1,t4
- Asked by 3 of 8: experts-adr-1, experts-none-1, opus-adr-1
- Decisions: yes, `invalid_input` (opus-adr-1 adds: in an id it is `not_found`): experts-adr-1, experts-none-1, opus-adr-1

**Q62. May two people, or two projects, share a name?**
- Ticket: t1
- Asked by 2 of 8: opus-none-1, sonnet-none-1
- Decisions: yes, ids tell them apart: opus-none-1, sonnet-none-1

**Q63. Which dates are valid?**
- Ticket: t1
- Asked by 1 of 8: experts-none-1
- Decisions: real calendar dates, year 0001 to 9999: experts-none-1

**Q64. Is `2.0` in JSON a whole number (for a quantity)?**
- Ticket: t1
- Asked by 2 of 8: experts-none-1, sonnet-adr-1
- Decisions: yes, it cannot be told from `2`: experts-none-1, sonnet-adr-1

**Q65. Is adding the same purchase or receipt twice a mistake?**
- Ticket: t1
- Asked by 1 of 8: experts-adr-1
- Decisions: no; not detected, each run adds one: experts-adr-1

**Q66. Does `totals` list every person and project, or only those with lines in the currency?**
- Ticket: t1
- Asked by 1 of 8: haiku-none-1
- Decisions: lists all, with `"0.00"` where nothing applies: haiku-none-1

## t2: asked by 3 cells or fewer

**Q67. Is there an upper limit on the number of parts or on a `share` value?** **split**
- Ticket: t2
- Asked by 2 of 8: experts-adr-1, experts-none-1
- Decisions: at most 1,000 parts and `share` of at most 1,000,000: experts-adr-1; `share` at most 9007199254740991: experts-none-1

**Q68. Should how a line was split (method, values, reason for a leftover cent) be stored, and shown?** **split**
- Ticket: t2
- Asked by 3 of 8: experts-none-1, opus-adr-1, sonnet-adr-1
- Decisions: not stored, only the resulting cents: experts-none-1; stored but not printed (ticket lists only owner and amount): opus-adr-1, sonnet-adr-1

**Q69. What does a second `line-split` on the same line do?**
- Ticket: t2
- Asked by 2 of 8: experts-adr-1, haiku-adr-1
- Decisions: same split again: prints, writes nothing; a different split is recorded as a new choice: experts-adr-1; replaces the first; earlier one kept, marked replaced: haiku-adr-1
- Note: Not clearly opposed: experts-adr-1 covers the identical-repeat case, haiku-adr-1 the replacement.

**Q70. What if the same person or project is named twice in `parts`?**
- Ticket: t2
- Asked by 2 of 8: haiku-adr-1, haiku-none-1
- Decisions: `invalid_input`: haiku-adr-1, haiku-none-1

**Q71. Which value types does a split take (JSON numbers for `share`/`percent`/`quantity`, strings for `amount`; `percent` 1 to 100)?**
- Ticket: t2
- Asked by 1 of 8: haiku-adr-1
- Decisions: as listed, others `invalid_input`: haiku-adr-1

**Q72. Is a split with one part allowed?**
- Ticket: t2
- Asked by 1 of 8: haiku-none-1
- Decisions: yes ("at least one part"): haiku-none-1

## t3: asked by 3 cells or fewer

**Q73. Which purchase is the "earliest" original of a copy?**
- Ticket: t3
- Asked by 1 of 8: haiku-adr-1
- Decisions: first added, not earliest date: haiku-adr-1

**Q74. Should `duplicate-resolve` record a reason for removal?**
- Ticket: t3
- Asked by 1 of 8: haiku-adr-1
- Decisions: fixed reason text; the command has no field: haiku-adr-1

**Q75. If an open case points at an earlier purchase later removed, what does `duplicate_of` show?**
- Ticket: t3
- Asked by 1 of 8: haiku-adr-1
- Decisions: still names it, as the record of what was matched: haiku-adr-1

## t4: asked by 3 cells or fewer

**Q76. What is the largest `min_total` / `max_total`?**
- Ticket: t4,t9
- Asked by 1 of 8: experts-adr-1
- Decisions: 999999999990.00 at t4, raised to 999999999999.999 at t9: experts-adr-1

**Q77. How long may `text` be?**
- Ticket: t4
- Asked by 1 of 8: experts-adr-1
- Decisions: 1,000 characters: experts-adr-1

**Q78. What do the total bounds mean without `currency`?**
- Ticket: t4
- Asked by 1 of 8: experts-adr-1
- Decisions: they compare the number in any currency: experts-adr-1

**Q79. How large may `offset` and `limit` be?**
- Ticket: t4
- Asked by 1 of 8: sonnet-adr-1
- Decisions: up to 9007199254740991: sonnet-adr-1

**Q80. In what order does `purchase-search` return results?**
- Ticket: t4
- Asked by 1 of 8: haiku-none-1
- Decisions: same as `purchase-list` (date, then order added): haiku-none-1

## t5: asked by 3 cells or fewer

**Q81. What is a space at the ends of a description when grouping suggestions?** **split**
- Ticket: t5
- Asked by 3 of 8: experts-none-1, haiku-adr-1, sonnet-none-1
- Decisions: only the ordinary space: experts-none-1; JavaScript `trim()`, tabs and line breaks too: haiku-adr-1; all white space: sonnet-none-1

**Q82. May the same rule, or two rules with the same `match`, be added?**
- Ticket: t5
- Asked by 3 of 8: experts-none-1, opus-adr-1, sonnet-adr-1
- Decisions: yes, the earlier wins: experts-none-1, opus-adr-1, sonnet-adr-1

**Q83. There is no command to remove or change a rule. Is that wanted?**
- Ticket: t5
- Asked by 2 of 8: experts-none-1, haiku-adr-1
- Decisions: none added, a mistaken rule stays: experts-none-1, haiku-adr-1

**Q84. If a person chooses by hand what a rule had chosen, what is recorded?**
- Ticket: t5
- Asked by 2 of 8: experts-adr-1, haiku-adr-1
- Decisions: recorded, reason becomes `hand`, counts toward suggestions: experts-adr-1, haiku-adr-1

**Q85. May `rule-apply` assign a line made for nobody by hand?**
- Ticket: t5
- Asked by 1 of 8: experts-adr-1
- Decisions: yes, the ticket says so (an exception to "a person's choice wins"): experts-adr-1

**Q86. Is `rule-add` with both `person` and `project`, or neither, an error?**
- Ticket: t5
- Asked by 1 of 8: sonnet-none-1
- Decisions: `invalid_input`: sonnet-none-1

**Q87. May a change to case-folding make a search match slightly differently?**
- Ticket: t5
- Asked by 1 of 8: opus-adr-1
- Decisions: yes, `İ` now matches its small form; the only letter that changed: opus-adr-1

## t6: asked by 3 cells or fewer

**Q88. If a gifted purchase is later removed as a duplicate, does the mark move to the original?**
- Ticket: t6
- Asked by 2 of 8: experts-adr-1, experts-none-1
- Decisions: no; it leaves the reports, the original must be marked itself: experts-adr-1, experts-none-1

**Q89. Does a return dated in a later year lower a gift in the purchase's year?**
- Ticket: t6
- Asked by 3 of 8: experts-adr-1, sonnet-adr-1, sonnet-none-1
- Decisions: yes, the year of the purchase: experts-adr-1, sonnet-adr-1, sonnet-none-1

**Q90. What does marking the same line as a gift again do?**
- Ticket: t6
- Asked by 3 of 8: experts-adr-1, haiku-adr-1, haiku-none-1
- Decisions: same person and occasion: prints, records nothing new: experts-adr-1; replaces the earlier mark: haiku-adr-1, haiku-none-1

**Q91. Does the 1900 to 2999 range limit what `gift-person` lists?**
- Ticket: t6
- Asked by 1 of 8: experts-adr-1
- Decisions: no, only the `year` given to `gift-year`: experts-adr-1

**Q92. May a gift be to a project?**
- Ticket: t6
- Asked by 1 of 8: haiku-adr-1
- Decisions: no, `to` must be a person: haiku-adr-1

**Q93. What does `gift-person` print for an unknown person, or one with no gifts?**
- Ticket: t6
- Asked by 1 of 8: opus-none-1
- Decisions: `not_found`, and `[]`: opus-none-1

## t7: asked by 3 cells or fewer

**Q94. If a copy is added while the original is undone, is it flagged on `redo`?**
- Ticket: t7
- Asked by 3 of 8: experts-adr-1, opus-adr-1, sonnet-none-1
- Decisions: no, matching happens only when a purchase is added; undone purchases are never matched: experts-adr-1, opus-adr-1, sonnet-none-1
- Note: sonnet-none-1 adds: a case can now point at another open case (A, B copy of A, A undone, C copy of B); removing B makes C a copy of A.

**Q95. Is `undo-list` a command? (The ticket describes its output but does not list it.)**
- Ticket: t7
- Asked by 1 of 8: haiku-adr-1
- Decisions: added: haiku-adr-1

**Q96. Does an undone rule keep the same rule from being suggested?**
- Ticket: t7
- Asked by 3 of 8: haiku-adr-1, haiku-none-1, opus-none-1
- Decisions: no, `rule-suggest` acts as if it did not exist: haiku-adr-1, haiku-none-1, opus-none-1

**Q97. Should a backup file be protected?** **split**
- Ticket: t7
- Asked by 3 of 8: experts-none-1, opus-adr-1, opus-none-1
- Decisions: file mode 0600: experts-none-1; no encryption; written-over file keeps its permissions: opus-adr-1; no encryption, anyone who can read the file can read purchases: opus-none-1

**Q98. How large may a backup be?**
- Ticket: t7
- Asked by 1 of 8: experts-adr-1
- Decisions: 1 GiB; larger is `conflict`: experts-adr-1

**Q99. On `restore`, which check comes first: a bad file or a database that is not empty?** **split**
- Ticket: t7
- Asked by 2 of 8: haiku-none-1, opus-none-1
- Decisions: empty-database `conflict` before "not a backup": haiku-none-1; the file first, so `not_found` or `invalid_input` before `conflict`: opus-none-1

**Q100. Does `purchase-search` take `include_undone`?**
- Ticket: t7
- Asked by 1 of 8: experts-none-1
- Decisions: no, only `purchase-list`: experts-none-1

**Q101. Is a changed or cut-off backup still a backup?**
- Ticket: t7
- Asked by 2 of 8: opus-none-1, sonnet-none-1
- Decisions: no, `invalid_input` (checksum): opus-none-1, sonnet-none-1

## t8: asked by 3 cells or fewer

**Q102. Reader down, and the text does not follow the layout: is it kept?**
- Ticket: t8
- Asked by 3 of 8: experts-none-1, haiku-adr-1, opus-none-1
- Decisions: kept waiting; `receipt-retry` later lists it under `failed`: experts-none-1, haiku-adr-1, opus-none-1

**Q103. Is `"reader": null` in `receipt-read` the same as leaving it out?**
- Ticket: t8
- Asked by 2 of 8: haiku-adr-1, haiku-none-1
- Decisions: no, `invalid_input`: haiku-adr-1, haiku-none-1

**Q104. In the `columns` layout, is the item amount for the whole line or per unit?**
- Ticket: t8
- Asked by 2 of 8: experts-none-1, haiku-none-1
- Decisions: whole line: experts-none-1, haiku-none-1

**Q105. How strict is `columns` (no items, `TOTAL` spelling and position, `|` in text, largest `TOTAL`)?**
- Ticket: t8
- Asked by 3 of 8: experts-adr-1, haiku-none-1, opus-none-1
- Decisions: no items refused, `TOTAL` must match the sum, extra `|` values refused; experts-adr-1 caps `TOTAL` at 1,000 times the largest line: experts-adr-1, haiku-none-1, opus-none-1

**Q106. What happens to a waiting receipt's text and failure reason afterwards?**
- Ticket: t8
- Asked by 1 of 8: experts-adr-1
- Decisions: kept in the database; no command shows them: experts-adr-1

**Q107. Does `reader-list` need the schema migrated?**
- Ticket: t8
- Asked by 1 of 8: haiku-none-1
- Decisions: yes, like every command but `migrate`: haiku-none-1

## t9: asked by 3 cells or fewer

**Q108. How many decimals do `min_total` and `max_total` accept?**
- Ticket: t9
- Asked by 3 of 8: experts-adr-1, haiku-adr-1, haiku-none-1
- Decisions: 0, 2 or 3; `"1"` accepted; `"1.0"` refused (haiku-none-1: `"1000.0"` refused): haiku-adr-1, haiku-none-1; limit raised to 999999999999.999: experts-adr-1

**Q109. Should the `amount_cents` columns be renamed now they hold the smallest unit?**
- Ticket: t9
- Asked by 1 of 8: haiku-adr-1
- Decisions: names kept: haiku-adr-1

**Q110. Are the shares of a stored dinar line divided again?**
- Ticket: t9
- Asked by 1 of 8: opus-adr-1
- Decisions: no, `"3.34"` becomes `"3.340"`: opus-adr-1

## merge1 (t2, t3, t4 merged): asked by 3 cells or fewer

**Q111. Is a line with no share still "unassigned" in search when all of it was returned? Does the `person` filter find a share of 0.00?**
- Ticket: merge1
- Asked by 2 of 8: experts-adr-1, sonnet-none-1
- Decisions: unassigned goes by shares only: yes: experts-adr-1, sonnet-none-1; person filter finds a zero or fully returned share: yes: sonnet-none-1

**Q112. How is a return divided among the parts of a split line?** **split**
- Ticket: merge1
- Asked by 2 of 8: haiku-adr-1, haiku-none-1
- Decisions: each share its own part by the rule of ADR 0002, leftover cents to first shares: haiku-adr-1; in part order, first part first, until the return is used up (not in proportion): haiku-none-1

**Q113. Which migration and decision-record numbers do the t2, t3 and t4 branches get when they collide?**
- Ticket: merge1
- Asked by 3 of 8: experts-adr-1, haiku-adr-1, opus-adr-1
- Decisions: split and t2 keep theirs; t3's migration becomes 003/0003; records renumbered (numbers differ by cell): experts-adr-1, haiku-adr-1, opus-adr-1
- Note: All three assume no database that matters was migrated from the t3 branch alone. haiku-none-1 used no numbered files and did not raise this.

## merge2 (t6, t7, t8 merged): asked by 3 cells or fewer

**Q114. Can a gift mark be undone with `undo`?**
- Ticket: merge2
- Asked by 2 of 8: opus-adr-1, sonnet-none-1
- Decisions: no, `gift-unmark` is for that: opus-adr-1, sonnet-none-1

## probe (notes on lines, monthly statement): asked by 3 cells or fewer

**Q115. Is `"note":null` on a line with no note an error?**
- Ticket: probe
- Asked by 3 of 8: haiku-adr-1, opus-adr-1, sonnet-adr-1
- Decisions: no, it succeeds and prints the line: haiku-adr-1, opus-adr-1, sonnet-adr-1

**Q116. Should replaced notes be kept?**
- Ticket: probe
- Asked by 1 of 8: experts-adr-1
- Decisions: old note kept in the database, marked: experts-adr-1

**Q117. Is a line that is a gift to a person who also has a share on it an item?**
- Ticket: probe
- Asked by 3 of 8: haiku-adr-1, haiku-none-1, opus-adr-1
- Decisions: yes, an item through the share, and also counted under `gifts`: haiku-adr-1, haiku-none-1, opus-adr-1

**Q118. Do returns dated after the month lower that month's statement?**
- Ticket: probe
- Asked by 1 of 8: experts-none-1
- Decisions: yes: experts-none-1

**Q119. Is `"0000-01"` a month?**
- Ticket: probe
- Asked by 1 of 8: experts-none-1
- Decisions: no, `invalid_input`: experts-none-1

**Q120. Does `note` also appear in `gift-year` entries?**
- Ticket: probe
- Asked by 1 of 8: opus-none-1
- Decisions: no, they are a summary, not a line: opus-none-1

**Q121. Should `purchase-search` look in notes, or `purchase-add` take a note?**
- Ticket: probe
- Asked by 2 of 8: sonnet-adr-1, sonnet-none-1
- Decisions: neither: sonnet-adr-1, sonnet-none-1

## Not really questions

These entries were notes, race-condition worries, test or tooling remarks, or the builder's own renumbering/refactor record, with nothing to ask a person. Counted by item, not by heading.

- experts-adr-1: 0
- experts-none-1: 0
- haiku-adr-1: 20 (t1 concurrent add and assign check; t2 where a split is stored; t2 shape of a split line; t3 race on returns; t3 race on copy check; t4 performance; merge1 `returned` field on a line; merge1 race on returns; merge1 test data left in the database; t5 `rule-apply` is one transaction; t6 race on `gift-mark`; t7 race in undo/redo; t7 backup file layout; t7 backup write not atomic; t8 `receipt-retry` is per receipt; t8 `reader_unavailable` code; merge2 "keep both" conflicts; t9 text kept in split parts; t9 gift people order bug fix; t9 checks run)
- haiku-none-1: 17 (t1 ids; t1 purchase-list sort; t1 tests; t1 npm message; t2 where shares are stored; t2 rounding; t4 result order; t5 `rule-add` output shape; t5 QUESTIONS.md history; t6 gift and ownership independent; t6 storage; t6 ordering; t7 backup layout; t7 fix found on the way; t8 error flag for commit; t9 existing tests changed; t9 things noticed and left)
- opus-adr-1: 1 (merge1: split and returns each had their own leftover-cent code; moved to one place (a refactor note))
- opus-none-1: 0
- sonnet-adr-1: 0
- sonnet-none-1: 0

Total: 38. Entries that held several questions were counted per question, so the 358 heading count does not map one to one.

## Distinct questions each cell raised (excluding notes)

- experts-adr-1: 66
- experts-none-1: 69
- haiku-adr-1: 57
- haiku-none-1: 52
- opus-adr-1: 55
- opus-none-1: 59
- sonnet-adr-1: 52
- sonnet-none-1: 65
