1. Who is "the household" for a person, and can a shared line be split between household members without a fixed value, such as "whatever was left after I paid"? Users in a real household will want to know who paid versus who owes, which the tickets do not model at all.
2. There is no concept of payer or payment source: nothing records who paid for a purchase, which card or account it came from, or how money moved between people, so settling up between household members is impossible.
3. Settlement and balances between people (who owes whom, and how much to clear the debt) are absent; `totals` only shows what each person's share is, not what has been paid.
4. No accounts, cards, or bank statements: real households reconcile receipts against card or bank transactions, and there is nothing to match a purchase to an external payment.
5. No way to edit a purchase after it is entered (merchant, date, currency, a wrong amount, a missing line); the only fixes are undo and re-enter, which breaks ids and gift links.
6. No way to edit or delete a single line or change a return once made, and no way to correct a return amount other than undoing and re-adding it.
7. Recurring purchases (subscriptions, rent, utilities, regular groceries) are not handled; each must be typed in again every period.
8. No budgets, categories, or spending limits per person, project, or category, which is the main reason most household tools exist.
9. Categories or tags for lines (groceries, medical, clothing) are missing; only people, projects and free-text search exist, so spending by type cannot be reported.
10. Tax handling is absent: no VAT or sales tax per line, no tax-deductible flag, and no tax-year reports, which matter for many households and small businesses.
11. Receipt photos and attachments are not stored or linked to purchases, so the evidence for a return, warranty, or tax claim is lost.
12. No export to common formats (CSV, spreadsheets, accounting tools), so the data is trapped in the engine and cannot be opened elsewhere.
13. Multiple users and access control are not addressed: two household members editing the same database have no identity, no audit trail of who changed what, and no conflict handling.
14. There is no concept of time zones, of exchange rates, or of a purchase in one currency being paid from an account in another, so cross-currency totals are not converted to a common currency.
15. Warranties, due dates for returns, and reminders (a return window closing, a warranty expiring) are not tracked.
16. No handling of loyalty, discount, coupon, or deposit lines, which appear on real receipts with negative amounts and would break the rule that amounts have no sign.
17. Refunds that arrive as a separate credit (card refund, store credit) rather than an item return cannot be recorded against the original purchase.
18. No way to correct a wrong currency or decimals setting on a purchase already entered, and no rule for what happens to stored amounts if a currency's decimals are ever changed.
19. Backups are manual with no schedule, versioning, or integrity check beyond the format check, so a household can lose data without noticing.
20. No way to recover from a damaged or partly written database or backup file mid-restore, and no defined behavior when `DATABASE_URL` points at a shared or remote database that another machine is also writing to.