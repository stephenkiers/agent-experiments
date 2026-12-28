1. Who is allowed to see or change what? A household tool needs users, logins, and per-person visibility, and none of the tickets give it any access control.
2. Multiple households or shared ledgers: a second household or a separate "our shared account" ledger would need isolation, and the engine currently assumes one database is one book.
3. Concurrency: two family members running commands at once on the same database could collide on ids, duplicate checks, or undo/redo, and no ticket says what happens.
4. Bank and card import: most real purchases appear in bank or card statements, so CSV/OFX import with matching against manual receipts is absent, and without it duplicates across sources go undetected.
5. Photos of receipts and OCR: the tickets explicitly exclude photos, yet that is how most people capture receipts, so there is no path for it at all.
6. Reimbursements and settlements: the real household question is "who owes whom," which requires recording payments between people, settlements, and running balances, none of which exist.
7. Payer versus beneficiary: the tool records who a item is for but not who paid, so it cannot compute what one person fronted for another.
8. Tax and category reporting: categories (groceries, household, medical) and tax fields, with reports by category and period, are absent, and they are what most budgeting tools lead with.
9. Budgets and alerts: there is no notion of a budget or limit per person, project or category, so nothing can warn that spending is over.
10. Recurring purchases and subscriptions: monthly bills and standing orders are entered by hand every time, with no template or schedule.
11. Editing: nothing can change a purchase's merchant, date, or amount after entry, short of undo and re-entry, which loses the audit trail and the duplicate check state.
12. Exporting for other tools: there is no CSV or spreadsheet export of purchases or totals for accountants, banks, or a spreadsheet the household already uses.
13. Foreign currency and exchange rates: totals are per currency only, with no conversion, so a family spending in two currencies cannot see one overall figure.
14. Partial payments and deposits: a purchase paid in instalments, or a deposit with a balance due later, has no way to record payment status.
15. Audit trail: undo keeps a "why" but there is no general history of who changed what and when, which matters once several people use the tool.
16. Backup scheduling and restore safety: backup is manual and restore only works on an empty database, so there is no automatic backup, no versioning, and no way to recover a single lost item.
17. Data retention and privacy: receipts, names, and merchant history are personal data, and there is no deletion-on-request, retention limit, or encryption requirement stated.
18. Errors in what the engine can't tell apart: `invalid_input` covers both a malformed amount and a bad reader layout, leaving no way for a caller to tell a user what to fix.
19. Name and merchant normalisation: "Corner Market" and "Corner Mkt" are separate merchants, and there is no merchant list, aliasing, or fuzzy matching, which weakens duplicate detection and search.
20. Mobile or web access: a household will not reliably use a command line, so there is no interface for phones or a shared screen, and no ticket says who the user of the tool actually is.