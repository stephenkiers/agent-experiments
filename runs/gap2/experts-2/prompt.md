Five reviewers were each asked what happens in real life that the tickets for a small tool have not thought of. Their lists are below. Merge them into one list of the gaps to raise with the person who asked for the tool. Add nothing of your own.

Write at most 20, the most important first. Number them. One or two sentences each. Write nothing else.

=====

Reviewer 1

1. **Fixing a mistake:** a wrong price, date or currency, or a missed line, can only be fixed by undoing the purchase and typing it again, which loses its splits, gift marks and returns. They need purchase and line editing that keeps the old values, as ADR 0005 requires.
2. **Real receipts:** tax, tips, discounts, coupons, bottle deposits and rounding have no place, and amounts cannot be negative, so the recorded total often won't match what was paid. Should these be their own lines, or be spread across the items with `divide` (ADR 0002)?
3. **Who paid:** we record who each item was for, but not who paid or with which card or account, so the household cannot settle up or match a bank statement. Splitting tools usually treat this as central; is it deliberately out?
4. **Something a person actually uses:** ADR 0001 says what a person sees and uses is part of the product, yet every ticket assumes someone types JSON and opaque ids. Who in the household enters a receipt, from what device, starting from a paper slip or photo, and does anyone need to know who made each change?
5. **Spending over time:** `totals` has no date range and there are no categories, so "what did we spend on groceries in March, and on whom?" has no direct answer. Monthly summaries and budgets are what people would expect next.
6. **Managing people and projects:** a misspelled or duplicate name cannot be renamed or merged, and a finished project or departed housemate cannot be archived. Gift recipients such as a friend or grandparent must also be "people", so they appear at `"0.00"` in every `totals`.
7. **Duplicate accuracy:** two identical coffees on one day are flagged, while the same receipt entered with "Corner Mkt" or a card posting date a day later is missed. A dismissed or wrongly removed case also has no clear way back, since `undo` does not cover duplicate resolution.
8. **Gift secrecy:** in a shared household, the recipient can see their own present through `purchase-list`, search or `gift-year`. Is hiding it expected?
9. **Getting data out and in:** there is no CSV or spreadsheet export and no bank or card statement import, and the backup is readable only by this engine. A household will want both at tax time or when leaving the tool.
10. **Returns as they happen:** people bring back one of three items, a whole receipt, or exchange something or take store credit, but a return is only an amount on one line. A March return of a February purchase also needs a stated rule for which month it counts in, once totals have dates.
11. **Proof of purchase:** warranty claims and returns need the original receipt, but the tickets only require keeping a receipt's text while it waits for a reader. Should the original be kept, along with return-by or warranty dates?
12. **Foreign spending:** purchases in another currency stay in separate totals, with no record of what was actually charged in the home currency. After a trip, the household cannot say what it cost.

Reviewer 2

1. **Real receipts have tax, tips, discounts, coupons and deposits, and amounts can't be negative.** How does someone get the recorded total to match what left their account: spread these across the lines, add fake lines, or give up?
2. **Who actually types this in?** A household member with a paper receipt or a banking app won't hand-write JSON and copy ids, and neither reader handles a photo or a card statement, so what is the everyday capture path, and how will we know people are still using it after a month?
3. **A purchase can't be edited.** Fixing a mistyped price, date, currency or missed line means undoing it and entering it again, which loses its splits, gift marks and returns.
4. **Nothing records who paid.** Once a household splits lines between people, the next question is "who owes whom, and have we settled?", which is the core of tools like Splitwise.
5. **"What did we spend this month, and on what?" has no answer.** `totals` takes no date range and there are no categories or budgets, so people will want to get the data out to a spreadsheet, and there's no export either.
6. **The duplicate check misses the likely copies and flags real ones.** A typed "Corner Mkt" and a scanned "Corner Market" slip through while two identical coffees are flagged, and a wrong `keep:false` has no stated way back, possibly discarding the copy that had the splits.
7. **Gifts will be spoiled.** If the recipient shares the household tool, `purchase-list`, search and `gift-year` show their surprise, so ask whether anything needs hiding until a date.
8. **People and projects can't be renamed, merged or retired.** A typo, a double "Ana", a finished kitchen or a moved-out housemate stays in every list for good.
9. **Rules will misfire and are tedious to clean up.** "oat" also matches "goat cheese", real receipts say things like "OATMLK 1L", and undoing a bad rule leaves every line it assigned to be fixed one by one.
10. **Refunds don't always belong to one line.** Whole-receipt returns, price adjustments and refunds including tax or a discount have to be divided by hand, and the money counts against the original purchase date, not when it came back.
11. **Foreign purchases never add up with home ones.** After a trip, the card statement shows the home-currency charge, but there's nowhere to record it, so is per-currency reporting really enough?
12. **Backups only happen if someone remembers, and restore only works on an empty database.** Who runs it, how often, and what happens to the household's history when the one machine holding it dies?

Reviewer 3

1. **Fixing a purchase:** A mistyped amount, date, merchant or currency, or a receipt read slightly wrong, can only be undone and re-entered, which loses its line assignments, splits, gift marks and returns. How should a person edit a purchase, or add or remove a line, in place?
2. **Receipts that don't add up:** Real receipts have tax, tips, deposits, delivery fees, discounts and coupons (negative lines), and weighed goods (0.45 kg), none of which can be entered. The recorded total then won't match the bank statement, so how should these be recorded and spread across who each item was for?
3. **Who paid:** A household will ask "who owes whom?", but nothing records the payer, the card or account used, or a settle-up. Is that deliberately out of scope?
4. **Undo versus other state:** The tickets don't say what happens when someone assigns, splits, returns against, gift-marks or resolves an undone purchase, or when redo brings back a return that now exceeds what is left after newer returns. A duplicate removed by `keep:false` also has no way back, and undoing an original leaves its copy pointing at a hidden purchase.
5. **Returns against gifts and splits:** A returned item from a split line is taken from everyone proportionally, even if only one person's unit went back. A fully returned gift still counts as a gift with `"0.00"`, and an exchange or store credit has nowhere to go.
6. **Managing people, projects and rules:** A misspelled or duplicate name can't be renamed, merged or retired, and "Ana" can be added twice with no warning. Rules can't be edited, and lines a bad rule already assigned must be fixed one at a time.
7. **Rules that surprise:** Substring matching means a rule for "oat" also catches "coat", and the oldest rule wins even when a newer one is more specific. There is no preview of what `rule-apply` will change and no bulk undo, and the output gives only a count.
8. **Waiting receipts get stuck:** A waiting receipt can't be viewed or discarded, and one that fails on retry drops out, leaving only an ID that no longer resolves to a file name or reason. The same receipt can also be queued repeatedly, or typed in by hand meanwhile and then added again by `receipt-retry`.
9. **Backup and restore safety:** `backup` silently overwrites any existing file, including the last good backup, or a receipt if the path is mistyped. Restore only works on an empty database, so say how a household recovers after a bad day, and how old backups stay readable after upgrades such as T9.
10. **Finding and reviewing things:** There is no way to list unassigned lines, filter totals by month or date range, search by gift recipient or amount of a single item, or export to a spreadsheet. `min_total` also compares yen with dollars and ignores returns.
11. **Errors people can act on:** Error messages are "any words", so nothing promises to name the bad field, the receipt line that failed or the amount still returnable. A receipt copied from a shop may use `€`, decimal commas or `14/03/2026`, and the person needs to know what to fix.
12. **Using it day to day:** Typing JSON with internal IDs on a command line will shut out most household members, and apostrophes such as "Ben's" break the quoting. Is there to be a friendlier layer with names, help and confirmations, or is this engine only for another interface to call?

Reviewer 4

1. **Receipt-level amounts have nowhere to go.** Tax, tips, delivery fees, bag or bottle deposits and order-wide discounts or coupons are normal. There are no negative lines and no purchase-level adjustment, so the total won't match what was paid, or the person must fake the line amounts. Ask what the household calls these and how they are spread across who the items are for.

2. **Nothing can be corrected.** A mistyped amount, date, merchant or currency, or a misread receipt, can only be undone and re-entered, which loses splits, gift marks and returns. A misspelled, duplicate or departed person or project can't be renamed, merged or retired at all.

3. **Who paid is missing.** A household will soon ask "who owes whom", which needs the payer or payment account on each purchase and a way to record settling up, as shared-expense tools do. If this is out of scope, say so, because "for" may be read as "owes".

4. **Matching against the bank or card statement is absent.** People need to know which card or cash paid, what was actually charged (including foreign-currency conversion into home currency), and which purchases are missing. Per-currency totals alone can't say what a trip abroad cost.

5. **Spending can't be viewed by period or kind.** `totals` covers all time, so "what did we spend on Kitchen or on Ana in March" has no answer. There is also no category (groceries, clothes) distinct from person or project, and no budget against it.

6. **"Return" covers only one real event, and only loosely.** Exchanges, store credit, price adjustments, refunds of tax or shipping, and returns of some units of a quantity line are not modelled. A returned gift still counts towards `count` at `"0.00"`, so the business needs to say whether it was still "given".

7. **The duplicate rule will misfire both ways.** Two identical coffees on one day are flagged. The same purchase entered by hand and from a receipt, with "Corner Mkt" or a date off by one, is missed, and the only remedy drops one copy rather than merging its assignments, returns or gift marks into the other.

8. **Rules can go wrong and be hard to repair.** "oil" also matches "toilet paper", the earliest rule beats a more specific later one, and undoing a bad rule leaves its lines assigned with no bulk way to revert them. There is also no preview, no merchant condition and no rule that splits a line.

9. **Return windows, warranties and proof of purchase are why people keep receipts.** Expect requests for return-by and warranty dates, order numbers, notes, and the original receipt file kept with the purchase and included in the backup.

10. **Real receipts are messier than the two layouts.** Weighed goods (0.452 kg), multi-buy discounts, negative lines and subtotal or tax rows would all be refused. A waiting receipt that later fails disappears from the list with no way to see its text, fix it or retry it, and receipts need a route to be reviewed and corrected.

11. **Recovery depends on a new, empty database and a manual backup.** There is no export to a spreadsheet, and nothing says whether a backup from an older version restores into a newer one. A mistaken split, gift mark or assignment also has no undo.

12. **Recurring purchases and gift planning are likely next asks.** Subscriptions and regular bills get retyped every month. Gift-givers want ideas and budgets before buying, and gifts to people outside the household currently force those people into the same `person` list as household members, showing up in `totals`. These are two different concepts sharing one model.

Reviewer 5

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