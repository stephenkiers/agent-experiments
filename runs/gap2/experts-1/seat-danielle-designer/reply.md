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