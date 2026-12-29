Five reviewers were each asked what happens in real life that the tickets for a small tool have not thought of. Their lists are below. Merge them into one list of the gaps to raise with the person who asked for the tool. Add nothing of your own.

Write at most 20, the most important first. Number them. One or two sentences each. Write nothing else.

=====

Reviewer 1

1. **Who paid?** Nothing records who paid or with what card or account, so the household can't answer "who owes whom" or match purchases against a bank statement. Is settling up in scope, as in Splitwise-style tools, or deliberately out?

2. **Real receipts don't equal the sum of their items.** Tax, tips, delivery fees, bottle deposits, coupons and whole-basket discounts need a place and a rule for sharing them out. Amounts can't be negative, and the `plain` layout has no printed total to check against.

3. **A typo can't be corrected.** There's no way to edit a merchant, date, currency, quantity or amount, or to add or drop a line, so the only fix is undo and re-enter, which loses splits, gift marks and returns.

4. **"What did we spend this month?" has no answer.** `totals` covers all time, and `purchase-count` can't break a date range down by person or project. The ticket should also say whether a later return counts in the month of the purchase or of the refund.

5. **How does anyone actually enter a week's shopping?** ADR 0001 says what a person sees and uses is part of the product, yet the tickets offer only JSON with opaque ids, and readers accept only two text layouts while a household has paper, photos, emails and PDFs. Is a friendlier front end or importer planned?

6. **There's no "what kind of thing was this".** A household will want groceries, clothing or utilities, with budgets against them, and using projects for this would collide with their meaning as who or what an item is for.

7. **People and projects can never be renamed, merged or retired.** A misspelled name, two "Ana"s, a finished kitchen or a lodger who moves out stays in every list and in `totals` indefinitely.

8. **A mistaken "not a keeper" answer on a duplicate is permanent to the user.** `duplicate-resolve keep:false` has no `redo`, and two identical coffees on the same day are easy to misjudge; meanwhile the same receipt entered with a slightly different merchant spelling is never flagged.

9. **Rules will misfire and can't be cleaned up in bulk.** `oat` matches "coat", a rule can't use the merchant or produce a split (such as rent or groceries always 50/50), and undoing a bad rule leaves every line it assigned as it was.

10. **Gift surprises aren't protected.** In a shared household, Ana can run `gift-year`, `purchase-list` or `gift-person` and see what she is getting, so ask whether that matters and who is allowed to see what.

11. **Money across currencies and cards never comes together.** After a trip, the household will want one figure in its home currency, based on what the card was actually charged, including exchange fees.

12. **Keeping proof and getting data out.** People need the receipt itself, return-by and warranty dates, and a spreadsheet export for taxes or reimbursement; the backup is engine-only, restores only into an empty database, and nothing makes one happen regularly.

Reviewer 2

1. **Fixing a mistake:** What happens when someone mistypes a price, date or merchant? With no edit command, they have to undo and re-enter the purchase, losing its splits, gifts and returns, so I'd want `purchase-edit` and `line-edit`.

2. **Real receipts don't add up as lines:** Tax, tips, coupons, discounts, bottle deposits and rounding are everywhere, but there's no clear way to record a negative line or spread an extra cost across items. How does the household get a total that matches the bank statement?

3. **Who paid:** We record who an item is *for* but not who bought it or with what card or cash. Without that, nobody can answer "who owes whom" or settle up, which is the core of tools like Splitwise.

4. **Getting data in:** Real households have paper slips, photos, emailed receipts and bank exports, and I haven't seen evidence that any of them look like `plain` or `columns`. If everything gets typed by hand, I expect people to quit within weeks, so which sources do they actually have?

5. **"What did we spend this month?"** `totals` has no date range and there are no categories or budgets, so groceries versus household versus fun can't be answered. What decision is the user trying to make with these numbers?

6. **Surprise gifts:** If Ana can run `gift-year` or `purchase-list` on the shared household database, Ana sees their own present. Does the tool need hidden gifts, or is it really for one bookkeeper only?

7. **People and projects are forever:** A typo, a double-added "Ana", a finished kitchen or a roommate who moves out can't be renamed, merged or archived.

8. **Duplicates in daily life:** Two identical coffees get flagged, while the same receipt entered as "Corner Mkt" slips through. A wrong `keep:false` also removes a real purchase with no stated way back, unlike `undo`.

9. **Returns are messier than one line:** People return a whole bag, exchange items or get store credit, and the refund often lands next month. Should spending drop in the month of purchase or the month of the refund, and what happens to a returned gift?

10. **Rules misfire:** A rule for "oil" also catches "foil", rules can't split a line, and a bad `rule-apply` can't be reversed in one step. Users need a preview, edits and bulk undo, or they'll stop trusting the assignments.

11. **Getting data out:** A backup only this engine can read doesn't help with taxes, reimbursements or a spreadsheet, so I'd add CSV export. Who will remember to run the backup at all?

12. **Return windows and warranties:** "Can we still take this back, and where's the proof?" is a big reason people keep receipts. Keeping the original receipt and a return-by or warranty date may be worth more than a second reader.

Reviewer 3

1. **No way to fix a mistake in a purchase.** A wrong merchant, date, currency, amount or missing line can only be handled by undoing and retyping, which loses splits, gifts, reasons and returns. A misread receipt is the everyday case, so add an edit command.

2. **Receipt lines that aren't simple items.** Real receipts have tax, tips, delivery fees, discounts, coupons, deposits and rounding, but amounts can't be negative and nothing spreads an extra charge across the lines' owners. Without that, totals won't match the bank statement, or everyone's share is quietly wrong.

3. **Who paid, and who owes whom.** A household splitting costs will expect to record the payer, see balances and mark settlements, as Splitwise does. Without this the person still does the sum on paper.

4. **The same receipt entered twice by two people, or slightly differently.** The exact merchant and total match misses "Corner Mkt" or a typo, and flags two real identical coffees. Nothing shows the two purchases' lines side by side, and `keep:false` may discard the copy that had the splits and gifts, with no stated way to get it back through `undo`/`redo`.

5. **Returns on things that were split, gifted or entered wrongly.** A refund may belong to one person's share (they returned their one of two items), can be for a quantity rather than an amount, or cover a whole receipt. Also say what happens when a line with returns is re-split, since past per-person totals will shift.

6. **People and projects can't be renamed, merged or retired.** A typo, a duplicate "Ana", a finished kitchen project or a flatmate who moves out stays forever in every list and total, and two identical names can't be told apart.

7. **Totals have no date range.** "What did we spend in March, and on what?" is probably the most common question, but `totals` covers all time and there are no categories or budgets, or a per-person breakdown of which lines make up a figure.

8. **Rules match too much and can't be checked.** "oat" also catches "coat" and "goat cheese", and the earliest rule beats a more specific later one. There is no preview, edit or reorder, and undoing a bad rule leaves all its assignments in place to be fixed line by line.

9. **Gift surprises and gift timing.** If others in the household can run `purchase-list` or `gift-year`, they see their own presents. Gifts are also dated by purchase, so a December purchase for a January birthday lands in the wrong year, and there is no way to plan or budget who still needs a gift.

10. **Receipts stuck or failing.** A waiting receipt can't be viewed or cancelled, a failed retry drops the stored text and returns only an ID with no file or reason, and retrying after typing it in by hand creates a double. Parse errors should also say which line is wrong.

11. **Raw JSON and opaque IDs are unusable for daily entry.** People will need to assign by name, find a line without copying IDs, split a whole receipt at once and see readable output, so decide whether this CLI is only the engine behind a UI.

12. **Backup and restore safety.** Backup silently overwrites any existing file, is manual, and can only restore into an empty database. A mistyped path or an old backup format could lose the household's only copy, so confirm overwrites and promise that newer versions restore older backups.

Reviewer 4

1. **Who paid?** The model knows who an item is *for* but not who *bought* it or from which account, so the household can't answer "who owes whom?", record a repayment or settle up. Shared-expense tools treat payer and beneficiary as separate concepts, and I'd settle that language before more is built on "person".

2. **Receipts don't only add up items.** Tax, tips, delivery fees, coupons, loyalty discounts and bottle deposits have no name in the model, and unsigned amounts can't express a discount, so `total` won't match what was actually charged. Decide whether these are spread across the lines or are a kind of line of their own.

3. **Mistakes can't be corrected.** A wrong date, amount, merchant or missing line means undoing the purchase and typing it again, which loses its splits, gift marks and returns. People expect to amend a purchase and keep its identity.

4. **"What did we spend on groceries this month?"** There are no categories or budgets, and `totals` has no date range. A project is being asked to stand in for a category, but a line can't be both "Kitchen" and "food".

5. **A return is usually of a particular thing.** If Ana's one of three shared items goes back, the refund is taken proportionally from everyone, and you can't say which unit or whose share it was. A fully returned gift also still appears, and is counted, as a gift of `"0.00"`.

6. **The duplicate rule will be wrong in both directions.** Two identical coffees on one day are flagged, while the same receipt typed as "Corner Mkt" or dated a day off slips through. `keep:false` also discards the newer entry for good, even if it's the better one, and it isn't said what happens to flags or returns when the original is undone.

7. **One "person" is doing two jobs.** A household member who shares costs and a gift recipient such as a grandparent or a friend are different concepts, yet every recipient will show up in `totals`. People and projects also can't be renamed, retired or merged when "Ana" gets entered twice.

8. **Gifts need to stay secret.** In a shared household tool, Ana can see her own present through `gift-year`, search or `purchase-list`. Ask who is allowed to see what, and who is using it.

9. **Rules are too blunt for real receipts.** "tea" matches "steak", receipts print things like "OATMLK 1L", and a rule can't depend on the merchant, split a line, or be reordered. A bad `rule-apply` can't be reversed as a batch, because undoing the rule leaves its assignments in place.

10. **The receipt itself is evidence.** For warranties, returns, taxes and disputes, people go back to the original, but after a successful read neither its text nor its image is kept. A failed retry even drops the only stored copy, and a waiting receipt can't be cancelled.

11. **Foreign purchases don't come home.** A trip paid in yen is charged to the card in the household's own currency, but there is nowhere to record that charged amount or a rate. The household never gets one figure for what it spent.

12. **Much spending has no receipt and repeats.** Rent, utilities, subscriptions and online orders are normally imported from bank or card statements or scheduled as recurring, then matched against receipts so they aren't counted twice. A CSV export for spreadsheets or tax time is also missing, since `backup` is only readable by the engine.

Reviewer 5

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