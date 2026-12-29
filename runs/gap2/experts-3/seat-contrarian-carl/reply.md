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