Five reviewers were each asked what happens in real life that the tickets for a small tool have not thought of. Their lists are below. Merge them into one list of the gaps to raise with the person who asked for the tool. Add nothing of your own.

Write at most 20, the most important first. Number them. One or two sentences each. Write nothing else.

=====

Reviewer 1

1. **No way to correct a purchase.** A misread price, wrong date or misspelled merchant can only be fixed by undoing and re-entering, which leaves behind its splits, gift marks and returns. Should there be edit commands that keep the old value, as ADR 0005 expects?

2. **Real receipts have tax, tips, discounts, coupons, deposits and delivery fees.** Amounts can't be negative and nothing spreads a receipt-wide charge across lines, so what is recorded may not match what was paid, and `plain` has no total to check it against.

3. **Nobody records who paid.** A household splitting lines will soon ask who owes whom, and to record paying it back; if that is intended, the payer should be captured now, and if not, say it is out of scope.

4. **Is the command line really what the household will use?** ADR 0001 counts what a person sees and uses as part of the product, yet no ticket gets past typed JSON and ids, or turns a paper or emailed receipt into the text the readers need.

5. **`totals` covers all time only.** People will ask what was spent this month or year, by person, project or kind of thing (with budgets perhaps), and nothing records a category or filters totals by date.

6. **People and projects can't be renamed, merged or retired.** A typo, a second "Ana", a finished kitchen or someone moving out stays in every list and total.

7. **Gift surprises aren't protected.** Anyone in the household can see a gift through `gift-year`, `purchase-list` or search, including its recipient, so ask whether that matters.

8. **Waiting and failed receipts are dead ends.** There is no way to discard a waiting one or to see later why one failed, so a receipt typed in by hand during an outage gets added again on retry.

9. **Duplicate matching on exact merchant and total will miss and misfire.** "Corner Mkt" or a card slip that includes a tip slips through, while two identical coffees in one day get flagged; ask whether reading the same receipt twice should be caught more firmly.

10. **Rules will misfire and are hard to repair.** "oat" also matches "goat cheese", an earlier broad rule always beats a later specific one, rules can't split, and undoing a bad rule leaves all its assignments in place.

11. **The original receipt isn't something the person can get back.** For warranties, returns and disputes they will want the receipt text or photo, and perhaps a return-by or warranty date.

12. **Protecting and taking out the data is left to memory.** A household needs scheduled backups, a way to restore without losing newer entries (or an explicit statement that there is none), and a CSV export for spreadsheets or taxes.

Reviewer 2

1. **No way to correct a purchase.** A mistyped amount, date, merchant or currency can only be fixed by undoing and re-entering, which loses its returns, splits, gift marks and hand assignments. A household will need to edit a purchase or line in place, and add or remove lines.

2. **Real receipts don't add up from item lines alone.** Tax, tips, delivery fees, discounts, coupons and deposit refunds are normal, but there are no negative lines and no way to share a charge across items, so the recorded total won't match the bank statement. How should these be entered and allocated among people and projects?

3. **Nobody records who paid.** A household splitting costs will soon ask "who owes whom?", which needs a payer, settle-ups and balances, as in Splitwise. Is that out of scope on purpose? If not, adding the payer now is far cheaper than backfilling it.

4. **Getting receipts in is the chore that decides whether the tool gets used.** The two readers take only neat text files, while real life gives photos, PDFs, email receipts and bank exports. Which of these does the household actually have, and should CSV/bank import come before a second invented layout?

5. **The obvious money questions can't be answered.** `totals` has no date range, and there are no categories, so "what did we spend on groceries in March, and what was Ana's share?" has no answer, and budgets are impossible. There is also no CSV export for a spreadsheet or tax time.

6. **People, projects and rules can't be maintained.** There is no rename, archive or merge, so a typo, a duplicate "Ana", a departed housemate or a finished kitchen stays forever. Rules can't be edited or reordered, and a wrong rule's past assignments must be cleared line by line.

7. **Duplicate detection misses the common cases and flags innocent ones.** A receipt entered by hand and then imported with a slightly different merchant name or date slips through, while two identical coffees on one day get flagged. Because `keep:false` "removes" the purchase with no stated way back, and it may be the copy with the better detail, can it be reversed or merged?

8. **Returns don't match how shops behave.** A receipt is often returned whole, refunds can include tax or deduct restocking fees, and they may arrive as store credit or an exchange. Splitting a return proportionally is also wrong when one person sends back their own units of a shared line.

9. **Foreign currencies stay in separate piles.** After a holiday, the household will want one figure in its home currency, using the rate the card actually charged. Should a purchase be able to record that settled amount?

10. **Warranties and return deadlines are why people keep receipts.** Consider a return-by or warranty date, a note, and the original receipt file attached to the purchase. Currently only waiting receipts keep their text.

11. **Gift records will be seen by their recipients.** In a shared household, `purchase-list` and `gift-year` reveal surprises, and gifts can only go to "people" who also appear in `totals`, so grandma and friends clutter the spending view. Do gifts need hiding, and do recipients need to be separate from household members?

12. **Daily use and safety depend on things nobody owns.** A JSON command line with opaque ids shuts out most of a household, and backup only happens if someone remembers to run it, with restore limited to an empty database. Who will actually type into this, from where, and how will we know after a month that they still do?

Reviewer 3

1. **Fixing a mistake in a purchase:** There is no way to edit a merchant, date, currency, line amount or description, or to add or drop a line. The only route is to undo and retype, which loses assignments, splits, gift marks and returns, so a single typo or misread receipt is costly.

2. **Finding and reviewing what was just read:** Receipts are never shown for checking before they are saved, and nothing lists the lines still unassigned (`unassigned` search returns whole purchases). People need a "needs attention" view covering unassigned lines, open duplicates and waiting receipts.

3. **Tax, tip, discounts and deposits:** Real receipts have sales tax, service charges, coupons and bottle refunds, but every line must be a positive item and the total is just their sum. The recorded total won't match the bank statement, so ask whether these need negative lines or charges spread proportionally across items.

4. **Who paid, and settling up:** The tool records who an item is for but not who paid or from which card or account. A household will soon ask "who owes whom?" and want to record a repayment, as bill-splitting tools do.

5. **Renaming and removing people, projects and rules:** A misspelled name, a finished project or someone who moves out stays in every list and total forever, and duplicate names are allowed, so two "Ana"s can't be told apart. Rename, merge and archive are needed.

6. **Totals over time:** `totals` has no date range, so "what did we spend on the kitchen in March?" can't be answered. Categories and budgets, common in comparable tools, are also absent, so ask whether projects are meant to stand in for them.

7. **Receipts that fail or get stuck:** A retry that can't parse a waiting receipt drops it and returns only an opaque id, after the user may have thrown the file away. Keep it with its filename, text and reason, let the user view or discard it, and make parse errors name the bad line.

8. **Gift surprises:** In a shared household, the recipient can see their own present in `gift-year`, `purchase-list` or search. Ask whether gifts need hiding, and also how to record a gift to someone outside the household without adding them to every totals list.

9. **Duplicates that are missed or go unnoticed:** A typed entry and a scanned receipt with slightly different merchant names or a bank posting date won't match, and `purchase-add` only shows an id in `duplicate_of`. Also, re-reading the same file or retrying a command should be flagged clearly, with both purchases shown side by side.

10. **Returns in real life:** A shop return often covers several items, a quantity ("one of the two"), or arrives as store credit, and a returned gift may be exchanged. Entering amount by amount against opaque line ids is slow and error-prone, and it isn't clear what happens to quantity-based splits.

11. **Usability of the command line itself:** Every action needs hand-written JSON and copied ids, unknown fields are silently ignored (a typo like `"preson"` in `line-assign` clears the assignment), and errors have free-form messages. A household needs names accepted in place of ids, rejection or warnings for unrecognised fields, and messages that say what to fix.

12. **Getting data in and out, and keeping it safe:** There is no CSV export or bank-statement import, and `backup` silently overwrites an existing file while `restore` only works on an empty database. Ask for an export a person can read, and protection against overwriting the only good backup with a bad one.

Reviewer 4

1. **A receipt-level total is often not the sum of its lines.** Sales tax, tips, service charges, delivery fees, bottle deposits, rounding, and discounts or coupons (which would be negative lines) can't be recorded or shared out fairly. The household's totals then won't match the bank statement, and real receipts may be rejected.

2. **Who paid is missing.** A household will want to know who paid, how (cash, which card) and who owes whom, including reimbursements and settling up, as tools like Splitwise do. "For a person" currently says who consumed, not who bears the cost.

3. **A purchase can't be corrected.** A wrong date, merchant, amount or missed line can only be fixed by undo and re-entry. That loses splits, gift marks, returns and ids, so we need to decide what "correcting a purchase" means, as distinct from undoing it.

4. **What do gifts, undo and duplicate removal do to the things that depend on them?** A fully returned gift still counts as a gift of 0.00, and an undone or removed purchase may still have returns that can be added, undone or redone against it. Redoing a return could also exceed the line amount if another was added meanwhile. State these invariants for the Purchase as a whole.

5. **The words "removed", "undone" and "returned" need one agreed meaning each.** Removing a duplicate appears permanent while undo is reversible, so a mistaken `keep:false` loses a real purchase. An undone original also leaves its copy's `duplicate_of` pointing at something that no longer counts.

6. **Duplicate detection will be wrong in both directions.** Two identical coffees on one day are flagged, while the same receipt typed by hand with a slightly different merchant name ("Corner Mkt") or a card-statement date is missed. Merchant probably deserves to be a concept of its own, with aliases, which rules and search would also use.

7. **Categories and budgets are absent.** "How much did we spend on groceries this month, and are we over?" is likely the first question a household asks, and "project" shouldn't be stretched to answer it. We also need totals by date range, since `totals` only covers all time.

8. **People, projects and rules change over time.** There is no way to rename, merge or retire them, such as a finished kitchen project, a child who moved out, "Ana" entered twice, or a wrong rule's past assignments. Retiring must keep history intact.

9. **Is "Ana the gift recipient" the same concept as "Ana the household member"?** Gifts to grandparents and friends will add them to every `totals` people list. Surprise gifts are also visible to the recipient in a shared household.

10. **Money across currencies and from the bank.** A trip abroad is paid in the home currency at some exchange rate with fees, and nothing links the two. People will also expect to import a bank or card statement and match it against receipts to find what was never entered.

11. **What happens after the purchase matters too.** People keep the receipt image or original text to prove a return or warranty, note return deadlines, and want refunds that aren't tied to one line (whole-order or goodwill credit, store credit, price adjustment).

12. **Recurring costs and getting data out.** Rent, subscriptions and utilities shouldn't be retyped monthly. A readable CSV export (for tax time or a spreadsheet) is a different need from an engine-only backup.

Reviewer 5

1. **There's no way to fix a mistake.** A wrong amount, date, merchant or currency means undoing and retyping the purchase, which loses its assignments, splits, returns and gift marks, so add `purchase-edit` and line add, edit and remove.

2. **T9 says old amounts keep their value, but what about a stored JPY `"1200.50"` or a two-decimal KWD split?** Decide whether migration rounds, refuses or flags these, including ones arriving from old backups or waiting receipts, because zero decimals can't print them.

3. **Real receipts have tax, discounts, coupons, deposits, tips and rounding.** With no negative or adjustment lines and no check of `plain` receipts against the amount actually paid, household totals will quietly disagree with the bank.

4. **`totals` covers all time.** The first household questions will be "what did we spend in March, per person?" and "how does that compare with February?", so it needs date ranges, and a decision on whether a return counts in its own month or the purchase's.

5. **Nobody records who paid.** Other shared-expense tools are built around who owes whom and settling up, so ask whether that's wanted before the data piles up without a payer.

6. **Undo, returns and duplicates collide in unspecified ways.** What happens if you return, split, gift or resolve something on an undone purchase, or undo the original that an open duplicate points to? And `keep:false` appears to be the one removal nobody can take back.

7. **Duplicate detection will miss and misfire.** Two identical coffees in a day get flagged, while the same receipt typed as "Corner Mkt" or dated a day off slips through; the same file can also sit in the waiting queue twice, with no command to cancel it.

8. **People and projects can never be renamed, merged, archived or removed.** A typo, a second "Ana", a finished kitchen or a departed flatmate stays in every list forever.

9. **One broad rule can silently misfile a lot.** "tea" matches "steak", and undoing the rule leaves its assignments in place, so offer a preview, whole-word matching, rule editing and a way to revert everything one rule assigned.

10. **Two people, or one retried command, will hit this at once.** Say what stops concurrent returns exceeding a line, two `receipt-retry` runs adding a purchase twice, or a timed-out `purchase-add` being entered again.

11. **The backup is the household's safety net, yet writing over it can destroy the only good copy if the write fails halfway.** Require an atomic replace, a format version that later engines can still restore, and a plain export such as CSV that is usable without the engine.

12. **Foreign purchases never meet home money.** A card charges the household in its own currency, but there's no charged amount or exchange rate, so a holiday or a project spread across currencies has no single total.