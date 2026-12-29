# Questions, and what was decided

## Who paid, and who owes whom

- **May `settle` record more than is owed?** Yes. It records money that was paid, and `owes` then
  shows the difference the other way round. Refusing it (`conflict`) is the alternative.
- **A repayment typed in wrongly: how is it taken back?** It cannot be undone; the ticket asks for
  no such command. A `settle` the other way cancels it in `owes`, though both records stay.
- **Can the payer be set or changed later, or on a receipt?** No. The ticket gives `paid_by` to
  `purchase-add` only, so purchases already stored and those from `receipt-read` have none.
- **Who owes a project's part, or a part that is for nobody?** No one. The payer bears it until the
  lines are assigned to people.
- **A person who pays no sales tax** still owes their part of the tax, as `totals` counts it
  (ADR 0023, 0025).
