1. Who is the household's "person" when two people share a card, a bank account, or a single login, and how do we record that one purchase was paid by one person but consumed by another?
2. Who pays, and who owes whom: the tool tracks what each item was for, but not who paid, so it cannot say who owes whom or settle shared expenses.
3. Are amounts in the same currency but different countries, or foreign-currency purchases with an exchange rate, recorded, and what happens to the converted total?
4. Taxes, service charges, delivery fees, tips and discounts or coupons appear on receipts but are not lines in this model, so how are they allocated and do the line amounts still match the receipt total?
5. What happens when a receipt's total does not match its items (rounding, missing lines, tax added later), since the `columns` reader only rejects it and the user has no way to correct a purchase after entry?
6. There is no way to edit a purchase, line, date, merchant or amount after it is added; only undo and redo exist, so typos force a full delete-and-re-enter cycle that loses the reason and gift history.
7. Shared items with a partner or child (a family shopping trip) need a way to be recorded with a default split that repeats, such as "groceries 50/50", without retyping each line.
8. Recurring bills and subscriptions (rent, utilities, streaming) are not modelled at all, so monthly totals and budgets for them cannot be produced.
9. There are no budgets or spending limits per person, category or project, and no warnings when they are exceeded.
10. There are no categories or tags for lines, so the household cannot ask "how much did we spend on food" beyond the free-text search.
11. Receipts are only plain text files; photos, PDFs, emailed receipts and bank-statement CSVs, which are how most real purchases arrive, have no path in, and there is no import for bank data to match against.
12. There is no way to attach the original receipt file to the purchase, so the evidence for a return or a warranty claim is lost once the text is read.
13. Time zones and dates are ambiguous for purchases made late at night or across borders, and there is no field for the time of purchase, so the "date" used for year and month totals may be wrong.
14. Returns are only partial amounts; there is no record of a return with a refund method, a store credit, or an exchange, and a store credit that is later spent is not tracked.
15. The duplicate check compares only merchant, date, currency and total, so two real identical purchases (two identical coffees on one day) are flagged, and a re-entry at a slightly different total is never caught.
16. Nothing says what happens to data privacy and access: the database is single-user with no login, no per-person permissions, and no audit of who changed what, which matters when a household shares it.
17. There is no export for a tax return, a spreadsheet or a budgeting app, and reports are only JSON, so the household cannot easily review or share results.
18. Gifts have no way to record the gift's recipient's giver, a gift card's balance, or whether a thank-you was sent, and gifts received (not just given) are not tracked.
19. Projects have no start or end date, status or budget, so a finished kitchen renovation and an open one look the same in `totals`.
20. The engine has no defined behaviour for a backup taken during an active command or a database that grows large, and no way to verify a backup restores to the same totals before relying on it.