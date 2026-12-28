T3 is done and committed as `8dc9e09` on branch `t3`. All 24 tests pass (`npm test`) and the typecheck is clean.

**What's in it**
- **Returns:** `return-add` adds a return against one line. It rejects zero or negative amounts with `invalid_input`, and refuses any return that would push the line's returns over its amount with `conflict`. Lines and purchases now carry `"returned"`.
- **Totals:** `totals` counts purchases less their returns. A return on an unassigned line comes off `unassigned`; on an owned line it comes off that owner.
- **Duplicates:** `purchase-add` (and therefore `receipt-read`) sets `duplicate_of` to the earliest purchase with the same merchant (ignoring case and surrounding spaces), date, currency and total. `duplicate-list` shows open cases in the order added.
- **Resolving:** `duplicate-resolve` with `keep:true` clears the flag. With `keep:false` it deletes the purchase, its lines and its returns. Resolving a purchase that isn't an open case is `conflict`; an unknown id is `not_found`.
- **Migration:** `migrate` adds the `duplicate_of` column with `ADD COLUMN IF NOT EXISTS`, so existing T1 databases pick it up.

**Decisions I made without asking** (also in `QUESTIONS.md`)
- Duplicate matching uses the purchase total as entered, before returns.
- Lines have at most one owner today, so a return comes off that owner whole. The ticket's proportional rounding rule is not coded, because no line can have two shares yet. It will need adding if multi-owner lines arrive.
- Removing a purchase is a hard delete. A removed purchase is always an open case, and an open case always has an earlier copy, so nothing points at a removed purchase and no re-pointing is needed.
- Return dates are only checked to be real calendar dates, not compared with the purchase date.

**One thing you need to act on:** `QUESTIONS.md` is on disk but not committed. This workspace's `.git/info/exclude` lists it (as it does `TICKET.md`), so `git add` refuses it. I didn't override that. If you want it in the repo, remove the exclude line or force-add it.