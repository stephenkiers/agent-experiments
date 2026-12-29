1. **Nobody can fix a typo.** With no way to edit a purchase's merchant, date, currency or lines, one wrong digit means undoing and retyping, which loses its splits, gifts and returns; a household will want `purchase-edit` on day one.

2. **Real receipts have discounts, coupons, tax, tips and bottle deposits.** Unsigned amounts and lines as the only source of `total` leave a discount nowhere to go, so has anyone checked that totals can match what the bank says was paid?

3. **T9 assumes old data fits the new rules.** A stored `JPY` amount of `"1200.50"` cannot both keep its value and print with no decimals, and old splits, returns and backups have the same problem, so say whether `migrate` rounds, refuses or preserves them.

4. **Redo can break the books.** Undo a `"10.00"` return, add another `"10.00"` return, then redo the first: the line has now returned twice its price, so this needs to be a `conflict`; likewise, decide whether an undone purchase still accepts returns, gifts, splits and assignments.

5. **Running it twice is normal life.** Two people, or one impatient retry, can record the same return twice, overshoot a line's limit through a race, or have two `receipt-retry` runs add one receipt twice; require atomic commands and test them concurrently.

6. **Duplicate detection will cry wolf and miss the wolf.** Two identical coffees in one day get flagged, while a typed "Corner Market" and a scanned "CORNER MARKET #42" do not, and `keep:false` can destroy a purchase carrying returns and gifts with no stated way back.

7. **Who actually paid?** Tools like Splitwise track the payer, balances and settling up, whereas this records only who things were *for*; ask whether "who owes whom" is wanted before the household discovers it cannot answer that.

8. **"What did we spend this month?"** `totals` is all-time only and `purchase-count` has no per-person or per-project breakdown, so there is no monthly or yearly view, budget or spreadsheet export for anything but gifts.

9. **Rules will misfire and be hard to correct.** "oat" matches "coat", an older broad rule always beats a newer specific one, and lines already wrongly assigned stay that way after the rule is undone, with no preview or bulk correction.

10. **People and projects are forever.** A misspelled or twice-added "Ana" cannot be renamed, merged or removed, and finished projects clutter `totals` indefinitely.

11. **The only backup can be lost while making a new one.** Writing straight over the existing file means a full disk or a crash leaves neither copy, so write to a temporary file and rename; also say whether next year's engine can restore this year's backup.

12. **Waiting and unreadable receipts are a trap.** A receipt cannot be cancelled, can be queued twice or typed in by hand meanwhile, and if it later fails to parse, its saved text apparently vanishes, possibly after the person has thrown the original away.