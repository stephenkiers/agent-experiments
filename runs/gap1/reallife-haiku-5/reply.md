1. Who is the household's owner and who can see what: the engine has no users, logins or permissions, so anyone with the database can read or change everything, including other people's gifts and spending.
2. Shared households need concurrent use, yet every run is a separate process with no locking, so two people adding purchases or returns at once can race on totals, duplicate checks and undo state.
3. There is no edit command for a purchase or line (fix a wrong amount, date, merchant or description); the only fix is undo and re-enter, which loses the original ids and any rules or gifts attached.
4. Currency conversion is absent, so a trip abroad or an online order in another currency cannot be combined into one household total; each currency is simply reported separately.
5. Payments and money movement are not tracked: nothing records who actually paid, who owes whom, settlements, reimbursements, or transfers between people, which is the core of splitting household costs.
6. Tax handling is missing: no tax or VAT lines, no tax-deductible or reimbursable flag, and no tax-year export, which many households need for returns and claims.
7. Recurring costs (rent, subscriptions, utilities, insurance) have no schedule, so budgets, expected versus actual spend, and reminders for missing bills cannot be produced.
8. No budgets or spending limits per person, project or category, and no alerts when a limit is approached or exceeded.
9. Categories are missing: rules can only assign people and projects, so there is no way to report spending by type (groceries, fuel, medicine) across the household.
10. Receipt images and attachments are not stored; the engine keeps only text, so the original proof needed for warranties, returns, and tax claims is lost.
11. Refunds and returns for store credit, exchanges, and partial deliveries that arrive later are modelled only as a positive amount against a line, with no reason, method or link to the card or account they went back to.
12. No accounts or payment methods: it does not record which card, bank or cash source paid, so reconciling against statements is impossible.
13. No import from bank or card statements, so every purchase must be typed or photographed by hand, and duplicates from statements versus receipts cannot be matched.
14. The duplicate rule ignores near-matches (a re-dated receipt, a total off by a cent, or a merchant spelled differently), so real duplicates slip past and innocent repeats are flagged.
15. Rounding and totals are fixed to the cent of a line, but there is no rule for rounding a whole purchase versus per-line tax or discount, so receipts with discounts or deposits (coupons, deposits, loyalty points) have no representation.
16. Negative lines (discounts, deposits, bottle returns) are rejected by the amount format, so common receipt entries cannot be recorded faithfully.
17. There is no way to export or report beyond JSON: no CSV, no monthly summary, no printable statement, and no way to hand the year's figures to an accountant or family member.
18. Data retention, deletion for privacy, and the fact that undo keeps removed data indefinitely are not addressed, and a household may need to erase a person's records entirely.
19. No way to correct or retract a gift mark's history or a person's name once used, and no handling of people who leave or are renamed, so reports may show stale or confusing identities.
20. No audit trail of who changed what and when beyond the undo list, so a household cannot tell when a figure was altered or resolve disputes about past entries.