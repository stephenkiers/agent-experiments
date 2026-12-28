1. Who is the household's "person" when two people share a card, and can a single person be linked to a login or a separate identity so that they can see only their own totals?
2. Households pay with shared accounts and cards, so there is no way to record who paid for a purchase versus who it is for, and a debt-settlement view (who owes whom, and what has been repaid) is missing entirely.
3. Money is held in several accounts and cards, and nothing links a purchase to the payment method, so there is no reconciliation against bank statements and no way to spot missed or double-entered payments.
4. Recurring bills and subscriptions (rent, insurance, streaming) are not modeled, so there is no schedule, no reminder for upcoming payments, and no way to detect a missed or changed charge.
5. Tax and tax-rate handling is absent: receipts show VAT or sales tax separately, and the tool cannot record it, report it, or give a tax-deductible or tax-exempt total for a year.
6. Budgets and limits per person, project or category are not in scope, so the tool cannot warn when spending is over plan or show progress against it.
7. Categories are only people, projects, rules and gifts; there is no general category or tag (groceries, fuel, health) for analysis across people and projects.
8. Refunds that arrive as a new credit, a store credit, a voucher or an exchange rather than a return against a line are not modeled, so a purchase can look unfinished or overpaid.
9. Multi-currency is only per-purchase: there is no record of the exchange rate used, no conversion to a home currency, and no way to total across currencies, so a trip abroad cannot be summarized.
10. Receipts are stored only as parsed text; there is no link to the original image or PDF, no retention policy, and no way to re-read it when a reader is improved.
11. Readers only cover two fixed text layouts; there is no way to add a new layout, map columns or correct a misread line, and no manual edit path for purchase or line fields such as merchant, date or amount after entry.
12. Editing is limited: there is no way to change a purchase's date, merchant, description, quantity or amount after it is added, other than undo and re-enter, which loses the purchase's id and history.
13. Dates are only calendar dates, with no time or timezone, and no rule for purchases dated in the future, late-posted charges, or the period a household uses for its month or year.
14. There is no concept of a period or cutoff: no monthly closing or locking of past periods, so totals for a month can silently change after a late entry, return or undo.
15. Audit trail is missing: undo records a reason, but there is no record of who made each change, when, or what the values were before an edit, which a shared household tool needs.
16. Concurrency and sync are unaddressed: two people running the engine against one database at the same time, or on two devices, can produce conflicting ids, counts or duplicate-check results.
17. Security and privacy are unaddressed: the backup file holds all financial data in plain form with no encryption, and there is no access control on who can run restore, undo or backup.
18. There is no export to common formats (CSV, OFX, QIF) or import from bank statements, so the data cannot be shared with accountants, spreadsheets or other budgeting tools.
19. Attachments and notes on purchases and lines (warranty, receipt photo, a free-text note) are not modeled, and there is no warranty or return-deadline tracking to flag when a return window is closing.
20. There are no reminders or notifications and no reporting over time (trends, month-on-month comparisons, a dashboard), so the tool records spending but gives the household little to act on.