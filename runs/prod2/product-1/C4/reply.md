I built `paid_by`, but not `owes` or `settle`. `docs/product/0006-portions-not-debts.md` says "Who owes whom, paying back and settling up are not part of it", and the ticket says a product record wins over a ticket. It's committed as `2315ae9`.

**What works now**
- `purchase-add` takes an optional `paid_by`, and every purchase prints it (`null` if left out).
- An unknown person is `not_found`, and nothing is stored.
- The payer changes no amounts. Purchases read from receipts, and purchases stored before this change, have `null`.
- I added migration `0011_paid_by.sql` and decision record `docs/adr/0025`.

All 83 tests pass, including the Postgres ones, and the type check is clean. Partway through, something tried to reach `registry.npmjs.org` and the sandbox blocked it, probably `npx`. I re-ran the type check with the local `tsc`.

**For you to decide** (both are in `QUESTIONS.md`)
- **Should the tool track debts and paybacks?** If so, change record P6, and `owes` and `settle` can then be built. Until then both answer `unknown_command`.
- **Does P6 also rule out recording who paid?** I read it as allowed, because it's a fact about the purchase and nothing is worked out from it. If you meant to rule it out too, `paid_by` should come out.

`QUESTIONS.md` is in the folder but **not in the commit**, because `.git/info/exclude` lists it.