Five reviewers were each asked what happens in real life that the tickets for a small tool have not thought of. Their lists are below. Merge them into one list of the gaps to raise with the person who asked for the tool. Add nothing of your own.

Write at most 20, the most important first. Number them. One or two sentences each. Write nothing else.

=====

Reviewer 1

1. **Real receipts have tax, tips, discounts, coupons, bag fees and deposits.** Amounts can't be negative and `total` is only the sum of the lines, so what gets recorded won't match what was charged; should these be spread across lines, kept as their own lines, or left out?
2. **There is no way to correct a purchase.** Fixing a wrong date, price, currency or missing line means undoing it and typing it again, which loses its splits, gifts and returns.
3. **A household will ask who paid and who owes whom.** `for` says who an item was for, but nothing records the payer, payment method or a settling-up payment, as shared-expense tools usually do; is that deliberately out of scope?
4. **"What did we spend this month, and on what?" has no answer.** `totals` takes no date range and there are no categories or budgets, and since returns come off the original line (ADR 0015), a January refund changes December's figures.
5. **The command line with opaque ids isn't something a household can use day to day.** ADR 0001 says what a person sees is part of the product, yet no ticket covers a phone or screen front end, or getting from a paper or emailed receipt to the text the readers need.
6. **Duplicate checking will miss real copies and flag real purchases.** "CORNER MKT #42" won't match a typed "Corner Market", while two identical coffees on one day will be flagged; the same receipt sent twice while a reader is down also waits twice, with no command to discard it.
7. **People, projects and waiting data can't be tidied.** A misspelled or doubled "Ana", a finished kitchen project or a housemate who moved out cannot be renamed, merged or archived.
8. **Gift surprises are visible to anyone who uses the tool.** If Ana shares the computer, `gift-year`, search and `purchase-list` show Ana's presents, so decide whether that is acceptable or whether this needs separate users or hidden gifts.
9. **Backups depend on someone remembering, and each one can overwrite the last good file.** The household needs scheduled or dated copies, a write that survives a crash, and a readable export (such as CSV) for taxes, insurance or leaving the tool; the file also holds their whole purchase history unencrypted.
10. **Proof of purchase matters later.** Return deadlines, warranties and insurance claims need the original receipt or a photo of it kept with the purchase, and ideally a reminder before a return window closes.
11. **Rules will misfire and be tedious to repair.** A match on "oat" also catches "Coat", and undoing a rule leaves its assignments in place, so there should be a preview for `rule-apply`, a way to reverse what one rule did, and a way to edit or reorder rules.
12. **Foreign purchases never add up with home spending.** A holiday paid by card is charged in the home currency at a rate the tool never records, so decide whether to store the charged amount or keep every currency separate for good.

Reviewer 2

1. **Who paid is never recorded.** A household will soon ask "who owes whom?", and this needs a payer on each purchase, a way to record paying each other back, and balances, as shared-expense tools like Splitwise have.

2. **There is no "what did we spend this month?"** `totals` takes only a currency, with no date range, and there are no spending categories or budgets, so the person cannot see groceries against eating out, or this month against last.

3. **A saved purchase cannot be corrected.** Fixing a mistyped amount, date or merchant, or adding a forgotten line, means undoing and re-entering it, which leaves its splits, gift marks and returns behind on the old one.

4. **Real receipts have tax, tips, discounts, coupons, bag fees and deposits.** With no negative or receipt-level lines, people must work out each item's share by hand or accept totals that don't match the bank statement.

5. **Getting purchases in is the real chore.** People have paper, photos, emailed PDFs and bank or card exports, not files in `plain` or `columns` layout, so who is expected to type these, and would a CSV or bank import deliver more value than a second reader?

6. **A return often belongs to particular units or a particular person.** If Ana returns their one of three shirts on a split line, the refund is spread over everyone's shares, and a fully returned gift still counts as a gift of `"0.00"`.

7. **Gifts are not secret.** In a shared household the recipient can see their own surprise through `gift-year`, `purchase-list` or search, so ask whether anything needs hiding and from whom.

8. **One wrong rule can mislabel many lines with no easy way back.** "tea" also fits "steak", undoing the rule leaves its assignments in place, and there is no preview, rule editing or way to list the lines a rule touched.

9. **Duplicate checks will miss real cases and removal is permanent.** "Corner Mkt" or a card date a day later slips through, while `keep:false` on the wrong one of two real coffees cannot be undone, even though T7 adds undo elsewhere.

10. **People and projects can never be renamed, merged, archived or removed.** Typos, a second "Ana", finished projects and gift recipients outside the household will clutter every `totals` for good.

11. **Money abroad and money out are only half covered.** A holiday purchase charged to a home-currency card has no converted amount, and there is no CSV export for a spreadsheet, tax time or an insurance claim.

12. **Who in the household will actually use JSON commands and opaque ids, and how will we know it's working?** If only one person can, ask whether the others need a simpler way in, and agree a success signal such as most weekly purchases entered and few lines left unassigned.

Reviewer 3

1. **There is no way to correct a purchase.** A wrong date, amount, merchant or currency, or a missed line, means undoing and retyping it, which loses its splits, gifts and returns (and a receipt can't be fixed this way without editing the file). People need to edit a purchase and its lines in place.

2. **Real receipts have tax, tips, discounts, coupons, deposits and rounding, but amounts can't be negative.** Decide how these are entered and shared across lines, and have the `plain` reader check a printed total, or household totals won't match the bank statement.

3. **Totals have no date range.** The first household question is "what did we spend this month, and on whom or what?", so `totals` needs `from` and `to`, with a stated rule for whether a return counts in its own month or the purchase's.

4. **Nothing records who paid.** A household sharing costs will want "who owes whom" and a way to record settling up, as Splitwise does; adding the payer later leaves all the old purchases blank.

5. **People, projects and gifts' recipients can't be renamed, merged, archived or removed, and two can have the same name.** A typo or a finished project stays forever, and giving a gift to a friend adds them to every household `totals`.

6. **A wrong rule is hard to spot and clean up.** "oil" also matches "toilet paper", there is no preview or reordering, and undoing the rule leaves its lines assigned; offer a dry run and a way to unassign everything a rule did.

7. **Removing a duplicate can't be reversed, and it always removes the later entry.** The later one may be the better one, with itemised lines and assignments, so show both side by side, let the person choose which to keep, and make the removal undoable.

8. **Errors and failed receipts don't say what to fix.** A bad receipt should name the offending line, and a waiting receipt that fails on retry shouldn't discard its stored text and report only an id.

9. **Waiting receipts can't be viewed or cancelled.** Someone who gives up and types the purchase in, or runs `receipt-read` again during an outage, will get a second copy at the next retry, possibly without it being flagged if the merchant is spelled differently.

10. **Using it means copying opaque ids between JSON commands.** Everyday use needs names accepted in place of ids, a list of just the unassigned lines, and a way to assign or split a whole receipt in one step.

11. **Gift surprises are visible to everyone who uses the tool.** `gift-year`, search and `purchase-list` show the recipient what they're getting, so ask whether gifts need hiding until a chosen date.

12. **Backups depend on someone remembering, and writing over the old file is risky.** An interrupted or mistaken `backup` can destroy the only good copy, so write safely, refuse to overwrite without being told to, and offer a CSV export that people can open in a spreadsheet.

Reviewer 4

1. **Nothing can be corrected.** A mistyped amount, date, merchant or currency, or a misread receipt, can only be fixed by undoing and re-entering, which loses its splits, gifts and returns. The household means "the same purchase, corrected", so it needs an edit that keeps the ids.

2. **Who paid is missing.** The model records who an item is *for*, but not who bought it or from which card or account, so it cannot answer "what do I owe you?" or be matched against a bank statement. Tools like Splitwise are built around payer and settlement.

3. **Real receipts don't add up to their item lines.** Tax, tip, delivery fees, coupons, whole-receipt discounts and bottle deposits have no home, and negative amounts are impossible. Decide whether these are spread across lines or recorded as their own concept, or the total will not match what was charged.

4. **"Spent" has no time period.** A household asks "what did we spend this month, or on the Kitchen since March?", but `totals` covers all time and only one currency. Date ranges, spending categories (groceries is neither a person nor a project) and a CSV export are what other tools offer here.

5. **The same purchase rarely looks identical twice.** "Corner Market" typed by hand and "CORNER MARKET #12" from a receipt, or a date off by a day, slip through, while two real identical coffees are flagged. A mistaken `keep:false` also has no stated way back, and it is unclear what happens to `duplicate_of` when the original is undone.

6. **Names and lists only grow.** People and projects cannot be renamed, merged or retired, and two "Ana"s can be added. A finished project or a person who has moved out stays in every total.

7. **A return is more than money off a line.** Exchanges, store credit, returning one of two units, and returning a gift (is it still "given", at `"0.00"`?) are all ordinary. Also say what the business means by `total`, since it is gross on a purchase but net of returns in `totals`.

8. **The gift year is not always the purchase year.** A December present for a January birthday lands in the wrong year, and gift ideas or things bought but not yet given cannot be recorded. If the recipient can use the tool, the surprise is also exposed.

9. **Foreign purchases have two amounts.** A yen purchase on a dollar card has both a price and a charged amount. Without the charged amount or a rate, no household total or gift comparison across currencies is possible.

10. **A wrong rule is hard to clean up.** `"oat"` also matches "coat", rules cannot express a split or a merchant, and removing a bad rule leaves its assignments in place. People will want a preview of `rule-apply` and a way to reverse what one rule did.

11. **Waiting and failed receipts are dead ends.** A waiting receipt cannot be discarded, or recognised if the same file is submitted twice. One that fails on retry vanishes with its text, leaving only an id the person can no longer look up.

12. **The receipt itself is not kept.** For warranties, return deadlines and disputes, people go back to the original, so a purchase should keep its source text or a file reference, and perhaps a "return by" date.

Reviewer 5

1. **There is no way to correct a purchase.** A mistyped amount, date, merchant or currency means undo and re-enter, which loses the line's splits, gift marks and returns; a `purchase-edit` with stated effects on those is the obvious missing command.
2. **Real receipts don't add up from positive item lines.** Tax, tips, delivery fees, coupons, loyalty discounts, bottle deposits and cash rounding all occur, but amounts have no sign and the total is just the sum of the lines, so the household's figures won't match the bank statement.
3. **T9 says old amounts keep their value, but some may not fit.** A stored `"1200.50"` JPY can't be printed with no decimals, and old backups and waiting receipts written the old way have the same problem; decide whether to round, refuse or grandfather them, including for returns and shares.
4. **Nobody records who paid, or with what.** A household that splits lines will soon ask "who owes whom?" and "which card was this?", which tools like Splitwise treat as central; if that is out of scope, say so now, because adding a payer later leaves all the history blank.
5. **`totals` has no date range.** "What did we spend this month, and on whom?" is probably the commonest household question, along with monthly comparisons, budgets per project and a CSV export for a spreadsheet.
6. **Removing a "duplicate" can destroy work, permanently.** The later copy may be the one carrying the assignments, returns or gifts, `keep:false` is not covered by undo or redo, and undoing the *original* leaves open what its copy's `duplicate_of` should show.
7. **The same money can easily be entered twice without being noticed.** Running `receipt-read` twice while a reader is down queues two copies, someone may type the purchase in while it waits, and two people or an impatient retry can run `receipt-retry` or `return-add` at the same moment.
8. **Waiting and failed receipts are a dead end.** There is no way to discard a waiting one, and one that fails on retry is dropped with its saved text and no reason given, possibly after the paper and file are gone.
9. **A return on a split line is spread over everyone.** If Ana's shirt goes back from a line split by quantity with Ben, Ben is credited too; a return needs a way to say whose share it was.
10. **People, projects and rules can't be maintained.** There is no rename, merge or archive, two "Ana"s are allowed, finished projects stay in `totals` forever, and a rule for `oat` will quietly claim "goat cheese" and "coat".
11. **Gifts are visible to the people receiving them.** In a shared household, `gift-year`, `purchase-list` and search spoil the surprise, so ask who else uses this; also decide whether a fully returned gift should still count as a gift given.
12. **Backup is the only safety net, and it writes over the old file.** A crash, full disk or backup of the wrong database can destroy the last good copy, and nothing says a backup from today's version will restore into next year's.