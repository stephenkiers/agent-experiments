Five reviewers were each asked what happens in real life that the tickets for a small tool have not thought of. Their lists are below. Merge them into one list of the gaps to raise with the person who asked for the tool. Add nothing of your own.

Write at most 20, the most important first. Number them. One or two sentences each. Write nothing else.

=====

Reviewer 1

1. **Receipts that don't add up to their items:** tax on top, coupons, loyalty discounts, tips, delivery fees, bottle deposits and rounding have nowhere to go, since no ticket provides for negative or receipt-level lines. Should these be spread across the lines (and so across who they're for), or kept separate, so that `total` matches what was actually paid?

2. **Correcting mistakes:** a wrong date, amount, description or quantity, or a missed line, can only be fixed by undoing the purchase and entering it again, which loses its splits, gift marks and returns. Editing needs a ticket, with old values kept as ADR 0005 requires.

3. **Who paid, and who owes whom:** the engine records who an item was for but not who bought it or with which card or account. Households and other splitting tools usually need balances and "settle up", so is that intended, or explicitly out?

4. **Spending over a period:** `totals` covers all time, so "what did we spend in March, on the kitchen or on Ana?" has no answer. Expect date ranges, monthly views, spending categories apart from person or project, and perhaps budgets.

5. **Managing people and projects:** nothing renames, merges, removes or closes them, so a typo, a duplicate "Ana", a finished kitchen or someone moving out stays in every list for good.

6. **Everyday use:** ADR 0001 says what a person sees and uses is part of the product, yet every action here is hand-typed JSON with opaque ids, and receipts must already be text files. Which ticket gets a paper or emailed receipt in, and lets someone quickly work through unassigned lines?

7. **Waiting receipts can't be dropped:** if someone types one in by hand during an outage, or runs `receipt-read` twice, `receipt-retry` adds extra copies. They need a way to see, discard and deduplicate the queue.

8. **Duplicates that slip through:** "Corner Market" and "CORNER MKT #12", a date a day off, or a hand-typed total without the tax won't match. Should matching be looser, and can a person flag or merge two purchases themselves, keeping the better-assigned one?

9. **Rules that go wrong:** `oat` also fits "coat", rules can't be edited, reordered, limited to a shop or made to split, and undoing a bad rule leaves all its assignments in place. People will want to preview a rule and reverse what it did.

10. **Gift surprises:** in a shared household, the recipient can see their own present through `gift-year`, search or `purchase-list`. Is secrecy needed, and more broadly, does it matter who is using the tool or who made a change?

11. **Money that comes back differently:** store credit, exchanges, price adjustments and late refunds don't fit a simple return, and a return next year silently changes last year's gift totals. Should past periods move, or should the refund count when it happened?

12. **Foreign purchases and getting data out:** a holiday purchase in yen is charged to the card in the home currency, but only the yen is recorded and nothing combines currencies. There is also no CSV export or bank-statement matching, only an engine-specific backup.

Reviewer 2

1. **No payer or settling up.** The tool records who an item was for but not who paid or from which account, so it can't answer the likely household question, "who owes whom?" Do you need payers, paybacks and balances, as shared-expense apps offer?
2. **Mistakes can't be edited.** A wrong price, date, merchant, currency or missing line means undoing and re-entering the purchase, which loses its splits, gift marks and returns. People will need to correct a purchase in place.
3. **Real receipts don't add up from item lines alone.** Tax, tips, coupons, loyalty discounts, bottle deposits and cash rounding need a way in, with a rule for sharing them across people. Without it, totals won't match the bank statement and negative lines get the receipt rejected.
4. **How does a paper or email receipt become one of these two text layouts?** If someone has to retype it, receipt reading saves nothing, so which shops and formats does the household actually have (photos, PDFs, bank exports)?
5. **Daily use means typing JSON and copying ids.** Ask who will enter purchases, where (at the shop, on a phone), and whether other household members can use this at all. A very small interface or name-based input may matter more than several of these features.
6. **There is no view of spending over time.** Households usually ask "what did we spend on groceries this month, and are we over budget?", but there are no categories, budgets or period summaries, and `totals` has no date range.
7. **Duplicate detection will misfire in both directions.** Two identical coffee runs on one day get flagged, while the same purchase typed by two people with "Corner Mkt" or a date one day off slips through. An open case also gives no warning beyond sitting in `duplicate-list`.
8. **People, projects and rules can't be tidied.** There is no rename, merge, archive or delete for people and projects, and no edit or reorder for rules. A broad rule such as "oat" also catches "coat", with no bulk way to reverse what it assigned.
9. **Gift surprises aren't protected.** Anyone in the household can run `gift-year` or `purchase-search` and see their own present, so ask whether gifts need hiding from the recipient.
10. **Return and warranty deadlines are missing.** People keep receipts to know whether something can still go back or is under warranty, and to find proof of purchase. Consider a return-by or warranty date and keeping the original receipt file.
11. **Foreign purchases stay in separate piles.** After a trip, the household will want one figure in its home currency, ideally the amount the card was actually charged. Also, T9 doesn't say what happens to an earlier `"12.50"` JPY amount: "keep their value" conflicts with printing no decimals.
12. **Data safety and getting data out depend on memory.** Backups happen only when someone runs them and overwrite the previous file, and there is no CSV or spreadsheet export for tax time or for leaving the tool.

Reviewer 3

1. **Fixing a typed or misread purchase:** Nothing can edit a merchant, date, amount, line or currency, so one typo means undoing and retyping, which loses splits, gift marks and returns. A user who scanned a receipt with one wrong line needs an edit that keeps everything else.

2. **Receipt totals that don't match the items:** Real receipts have tax, tips, delivery fees, discounts, coupons and bottle deposits, but lines can't be negative and there's no way to spread a charge or discount across lines. Either the total won't match the bank statement or people invent fake "Tax" lines that skew per-person totals.

3. **Who paid, and settling up:** The tool records who an item is *for*, not who paid or by what card or account. A household will quickly ask "who owes whom?" and "which card was this on?", as Splitwise-style tools answer.

4. **Totals and reports by period:** `totals` covers all time only, so "what did we spend on Ben in March, or on the kitchen this year?" can't be answered. Categories such as groceries or utilities are also missing, and budgets depend on them.

5. **Finding and reviewing unsorted or wrongly assigned lines:** There's no worklist of unassigned lines, and no preview of what `rule-apply` or a new rule would change. A broad rule like "milk" silently catches "milk chocolate", and undoing the rule leaves those lines assigned with no bulk way to revert them.

6. **Managing people, projects and rules:** A misspelled or duplicate name can't be renamed, merged, archived or removed, and a finished project stays in every list forever. Two people named "Ana" are also allowed without warning.

7. **Returns after real life happens:** A return can exceed what is sensible per item (there's no returned quantity), store credit and exchanges aren't covered, and a refund in a later month changes past totals with no date-based view. Re-splitting a line after a return also silently moves the refund between people.

8. **Duplicate detection misses and false alarms:** Two identical coffees on the same day get flagged, while the same receipt entered by hand and by reader ("Corner Mkt" vs "Corner Market", or a slightly different total) slips through. Users need to see both purchases side by side, and removing one as a mistake should be reversible, since `keep:false` appears to be permanent and outside `undo`.

9. **Gifts are a secret in a shared household:** Anyone running `purchase-list`, `search` or `gift-year` sees what they are getting. Gifts also can't be given to someone outside the household without adding them as a "person", which then clutters `totals`.

10. **Waiting and failed receipts can get lost:** A waiting receipt can't be viewed, cancelled or entered by hand, and retrying the same file twice while the reader is down queues it twice. A failed one is dropped with only an ID, so the user can't tell which paper receipt to re-enter or why it failed.

11. **Backup and restore safety:** `backup` silently overwrites any file at the given path, and restore only works on an empty database, with no check or preview of what a backup contains. Households also need a readable export (CSV) for spreadsheets or taxes, and a reminder or routine so backups actually happen.

12. **Using it day to day:** Typing JSON with opaque IDs, with error messages of "any words", is unworkable for a household. Users need names accepted in place of IDs, errors that say which field or line is wrong and how to fix it, and results that echo names rather than just IDs.

Reviewer 4

1. **A receipt is more than its items.** Tax, tips, discounts, coupons, delivery fees and bottle deposits have no place in the model, so totals won't match the bank statement and real receipts may be unreadable or wrong. Decide what the business calls these, whether negative lines exist, and how they are shared among the people on the other lines.

2. **Nothing can be corrected.** A mistyped date, price or merchant means undoing and re-entering the purchase, which loses its splits, gift marks, returns and reasons; `undo` also doesn't cover a wrong split, assignment or gift mark. People need to amend a purchase while it keeps its identity.

3. **Who paid is missing.** A household that splits lines will soon ask "who owes whom?", which needs a payer (and perhaps card or cash) and a record of settling up. Ask whether "for" means who consumed it or who bears the cost.

4. **There is no spending over time or by kind.** `totals` covers all history, and there are no categories such as groceries or utilities (a project is not one), so "what did we spend on food in March?" has no answer. Budgets and monthly reports are the core of comparable tools, and they need a rule for whether a return counts in the month of the purchase or of the refund.

5. **Older yen and dinar data may break the new money rule.** A stored `"1200.50"` JPY cannot both "keep its value" and print with no decimals. Ask what happens to such purchases, their shares and returns, and to old backups.

6. **"Duplicate", "removed" and "undone" are not yet one clear model.** What happens to an open case, or a `duplicate_of`, when the original is undone or later redone? A mistaken `keep:false` also seems to be permanent, unlike every other removal.

7. **The duplicate check misses the likely cases and flags innocent ones.** A hand entry and a receipt that spell the shop differently, or differ by a day, slip through, while two identical coffee runs are flagged. Merchant may need to be a concept of its own, with aliases.

8. **A bad rule is hard to clean up.** "milk" also catches "milk chocolate", receipts abbreviate descriptions, and undoing a rule leaves all its assignments in place. People will want to preview a rule, limit it by merchant, reverse what it did, and have it split a line (rent or internet shared 50/50).

9. **Returns don't follow what really happened.** If Ana returns their one of two split items, the refund still comes off everyone in proportion. Returns also can't say how many units came back, and exchanges and store credit aren't covered.

10. **People and projects can never be renamed, merged or retired.** Typos, two people with the same name, finished projects and someone moving out will all happen. A gift recipient such as Grandma must also become a "person" who shows up in household totals, which suggests household member and recipient are different concepts.

11. **Gifts are visible to the people they are meant to surprise.** In a shared household tool, `purchase-list`, search and `gift-year` reveal everything. Ask whether that matters, and also whether gift ideas or a budget per recipient are wanted.

12. **Foreign purchases have no home-currency value.** A trip paid by card is charged in the household's own currency, but the model can't record that charged amount or rate. Spending, settling up and gift years therefore stay fragmented by currency.

Reviewer 5

1. **Interesting that a tool full of human typing has no way to fix a typo.** Wrong merchant, date, currency, amount or a missing line means undoing and re-entering the purchase, which throws away its splits, gifts and returns; you need an edit command with stated rules for what happens to those.

2. **Has anyone held a real receipt up to these formats?** Tax, tips, delivery fees, coupons, deposits and whole-basket discounts have nowhere clear to go, and amounts can't be negative, so say how they are entered and shared across lines, or recorded totals won't match what was paid.

3. **T9 promises something it may not be able to keep.** A yen or won amount already stored as `"1200.50"` cannot both keep its value and print with no decimals, so decide whether to convert, round or reject it, including when restoring an older backup.

4. **"Who spent what" is here, but "who paid" is not.** Households usually want to know who owes whom, as Splitwise does, which needs a payer on each purchase, repayments, and a rule for who receives a refund.

5. **Nobody can ask "what did we spend in March?"** `totals` takes no date range and there are no categories or budgets; also decide whether a refund counts in the month of the purchase or of the return, since it can silently change last year's figures.

6. **The duplicate check will cry wolf and also miss things.** Two identical coffees in a day get flagged, a one-day or spelling difference slips through, and `keep:false` appears to delete for good, along with any splits or gifts on it; make removal undoable and say what happens to copies when the original is undone.

7. **Your backup is only as good as its worst night.** Writing over the existing file can destroy the only good copy if the disk fills mid-write, and nothing says backups are automatic, versioned, protected from prying eyes or restorable by a newer engine.

8. **A household means two people and one database.** Simultaneous or retried commands could add a purchase twice or let two returns exceed a line, and nothing records who entered or changed anything.

9. **Rules will confidently assign the wrong things.** `"oat"` matches "goat cheese", a later, more specific rule can never beat an earlier broad one, and `rule-apply` has no preview or way to reverse what it just did.

10. **The person getting the present can read the gift list.** Consider hiding gifts from their recipient, and note that a December purchase for a January birthday lands in the "wrong" year, while relatives outside the home clutter every `totals` output.

11. **People, projects and waiting receipts can be created but never managed.** There is no rename, archive, merge or cancel, so a misspelled "Anna", a finished kitchen or an unwanted queued receipt stays forever.

12. **The question too obvious to ask: will anyone keep typing this in?** Without photo capture, bank or card import, attached receipt images, return and warranty dates, or a spreadsheet export, the household may give up, so ask which of these is needed before polishing the rest.