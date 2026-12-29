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