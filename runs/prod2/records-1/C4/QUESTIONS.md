# Questions from C4 (who paid, and who owes whom)

- **May `settle` record more than is owed, or a payment where nothing is owed?** Decided: yes. It
  records money that changed hands, so the difference is then owed the other way.
- **How is a payer named for a receipt, or added or corrected later?** The ticket only gives
  `paid_by` to `purchase-add`. Decided: nothing more. So purchases from `receipt-read` and
  `receipt-retry`, and purchases stored before this, have no payer and make no debt.
- **Can a mistaken `settle` be taken back?** Not asked for, so there is no undo for it. A `settle`
  the other way round cancels its effect on `owes`; both records stay.
- **Should debts be passed along (A owes B, B owes C, so A pays C)?** Decided: no, only two people
  who owe each other are netted, as the ticket says.
- **What does `paid_by` print when no one is named?** Decided: `null`.
