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