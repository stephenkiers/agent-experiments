1. **Mistakes can't be corrected.** A wrong merchant, date, currency, quantity, amount or line can only be fixed by undoing and re-entering the purchase, which loses its splits, gift marks, reasons and returns.
2. **Real receipts don't equal the sum of their items.** Tax, tips, fees, deposits, discounts and rounding have no place or sharing rule, so totals won't match what was charged and `columns` will reject receipts whose `TOTAL` includes them.
3. **Nobody records who paid, or how.** The household can't see who owes whom, record settlements or match purchases to a card or bank statement, so ask whether this is in scope.
4. **"What did we spend this month, and on what?" has no answer.** `totals` has no date range, categories or budgets, and it's undecided whether a later return counts in the month of purchase or of refund.
5. **Entering a real week's shopping is impractical.** The tickets offer JSON, opaque IDs and two text layouts, while households have paper, photos, emails and PDFs, so ask which sources they have and whether a friendlier front end or importer is planned.
6. **Backups can destroy or strand the only good copy.** Backup is manual, silently overwrites files and restores only into an empty database; newer versions should also be able to restore older backups.
7. **Existing amounts in some currencies have no defined treatment.** Before real data is migrated, decide how old entries such as `"1200.50"` in `JPY` or two-decimal `KWD`, their shares, returns and backups are printed, summed and restored.
8. **Duplicate detection both misses and misfires.** Slight differences in merchant or date slip through, identical real purchases get flagged, `keep:false` can permanently discard the copy holding the splits or gifts, and its interaction with `undo`, `redo` and returns is unspecified.
9. **Waiting or failed receipts can be lost or doubled.** They can't be viewed or cancelled, a failed retry can drop the only stored text without a reason, and repeated reads or manual re-entry can create duplicates.
10. **Returns are messier than a refund amount.** People return particular units or one person's share, exchange items or get store credit, and the effects on shares, later re-splits and fully returned gifts are unclear.
11. **Gift surprises aren't protected.** Anyone sharing the tool can see their own presents through `gift-year` or `purchase-list`, so ask who uses it and who may see what.
12. **People and projects can't be renamed, merged or retired.** Duplicates and departed flatmates linger in lists and totals, and household members aren't distinguished from outside gift recipients.
13. **Rules assign the wrong things and are hard to undo.** "oat" matches "coat", rules can't use the merchant or split a line, and there's no preview, reordering or bulk reversal of bad assignments.
14. **The proof of purchase isn't kept.** Returns, warranties, taxes and disputes need the original receipt and often return-by or warranty dates.
15. **Data can't be exported for everyday use.** A CSV or spreadsheet export is needed for taxes, reimbursements, checking data or leaving the tool.
16. **Much spending is recurring or has no receipt.** Rent, utilities and subscriptions would need scheduling or bank-statement import, with matching so they aren't counted twice.
17. **Foreign spending never becomes one home-currency figure.** There's nowhere to record the rate, fees or amount the card was actually charged.
18. **Simultaneous or interrupted runs aren't addressed.** Two people could over-return a line, or two `receipt-retry` runs could add the same receipt twice.
19. **Gift tracking doesn't match how giving works.** Gifts take the purchase year rather than the giving date, and there is no planning, budgeting or joint gift.
