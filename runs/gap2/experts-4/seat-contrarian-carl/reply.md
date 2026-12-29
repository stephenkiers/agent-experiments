1. **There's no way to correct a purchase.** A mistyped amount, date, merchant or quantity, or a misread receipt, means undoing and re-entering it, which loses its splits, gift marks and returns; people, projects and gifts' `occasion` also need a sane correction path (rename, merge, retire).

2. **Real receipts have tax, tips, discounts, coupons, deposits and shipping.** With no negative or receipt-level lines, the recorded total won't match the bank statement, and `columns` will reject any receipt whose `TOTAL` includes them.

3. **T9 says old amounts keep their value, but an existing `"1200.50"` in `JPY` or two-decimal `KWD` entry has no defined treatment.** Decide how such rows, their shares and returns, and old backups are printed, summed and restored before anyone migrates real data.

4. **Nobody records who paid, or with what.** A household will soon ask "who owes whom?" and "which card was this?", which is the core of tools like Splitwise and is hard to backfill later.

5. **`totals` covers all time only.** The first real questions are "what did we spend this month, on whom, on which project, and against what budget?", including which month a later return counts in.

6. **Duplicate detection will both miss and misfire.** "Corner Market #12" or a date off by one slips through, two identical coffees get flagged, and `keep:false` permanently removes a copy that may hold the only assignments, returns or gift marks.

7. **The interactions between duplicates and undo are unspecified.** If the original is undone, does its copy still point to it or stay an open case, what does `redo` restore, and can a removed duplicate be targeted by `undo`, `return-add` or `line-assign`?

8. **Two runs at once, or a run killed halfway, aren't addressed.** Two people could over-return a line, or two `receipt-retry` runs could add the same waiting receipt twice.

9. **Backup is only as safe as its worst moment.** Writing over the old file can destroy the only good copy if it fails midway, and a backup should still restore after later versions change the schema; an export to CSV would also let the household leave or check its data.

10. **A receipt that fails on retry disappears from the waiting list, though the file may be gone by then.** Keep its text and the reason, allow it to be fixed or discarded, and stop repeated reads during an outage from queuing the same receipt several times.

11. **Gifts can spoil surprises and don't match how giving works.** A recipient sharing the tool can run `gift-year`, the year comes from the purchase date rather than when the gift is given, and there is no joint gift, gift for someone outside the household, or clear answer for a fully returned one.

12. **Substring rules will assign the wrong things.** "oat" matches "coat", the earliest rule beats a more specific later one, and there's no preview, reordering or way to reapply a corrected rule to lines the bad one already assigned.