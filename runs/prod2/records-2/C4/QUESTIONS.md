# Questions, and what was decided

## Who paid, and who owes whom

- **May `settle` record more than is owed?** Yes. It records money that did change hands, and the
  excess shows in `owes` as owed back. Refusing it (`conflict`) is the alternative.
- **Can a wrong `settle` be taken back?** The ticket asks for no way to, so `undo` does not cover
  it. A `settle` the other way for the same amount cancels it in `owes`; both records stay.
- **Can the payer be given or changed after a purchase is added?** No: only `purchase-add` takes
  `paid_by`. So purchases from `receipt-read` and `receipt-retry` have no payer and add nothing to
  `owes`. A command to set the payer would close this.
- **Should debts be simplified across three or more people?** No, only the two people's debts to
  each other are netted, as the ticket says.
- **Amounts finer than a currency allows** (yen stored when it had two decimals, ADR 0002) show in
  `owes` with their decimals, but `settle` takes only the currency's own, so such a remainder
  cannot be settled to exactly zero.
