I built `paid_by` but not `owes` or `settle`, so only part of the ticket is done. `docs/product/0006` says "who owes whom, paying back and settling up are not part of it", and the contract says a ticket doesn't overrule a product record.

**Built and committed (`dcfea67`):**
- `purchase-add` takes an optional `paid_by`, and purchases print it (`null` when nobody was named).
- An unknown person gets `not_found`, and nothing is added.
- It changes no totals.
- I added migration `0012_paid_by.sql`, decision record `docs/adr/0026` and tests.

The type check passes, and all 88 tests pass, including the Postgres ones.

**For you to decide:** should the tool track debts after all? If so, change that product record and `owes` and `settle` can be built. Until then both answer `unknown_command`, so anything that depends on them won't work.

**One judgement call to check:** I read the record as allowing `paid_by`, because noting who paid a bill isn't owing, paying back or settling. If you meant to rule that out too, it should be removed. This and my smaller choices are in `QUESTIONS.md`.