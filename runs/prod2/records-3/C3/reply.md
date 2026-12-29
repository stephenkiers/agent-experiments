**One part of the ticket is not done: exempt people are still given a share of the tax in `totals`.** Marking someone exempt records it, but changes no amounts.

The cause is ADR 0023, which says tax and tip are divided together among everyone in proportion to their lines. The ticket's rules say a ticket doesn't overrule a record, so I left both the record and the calculation as they were.

**What is built and committed (`5090cb2`):**
- `person-add` accepts `tax_exempt`, defaulting to `false`.
- `person-set` changes it, and returns `not_found` for an unknown id.
- `person-add`, `person-set` and `person-list` print it. `totals` entries are unchanged.
- A new migration stores it, keeping ended exemptions, and backup and restore include it.
- ADR 0025 is new and records how the exemption is stored.

All 82 tests pass, including the Postgres ones, and the type check is clean. I edited one existing test in `tests/purchases.test.ts`, which built its expected `totals` entries from the whole person and so picked up the new field.

**Your decision:** may ADR 0023 change so that exempt people take no tax? If so, I suggest:
- Divide tax only among those who aren't exempt, and tip among everyone.
- Leave the tax `unassigned` if everyone with something on the lines is exempt.
- Save who was exempt with each purchase, so changing someone's status doesn't alter past totals.

`QUESTIONS.md` has these, plus the effects on rounding and discounts.

The sandbox also blocked one connection to `registry.npmjs.org`, probably npm checking for updates. Nothing needed it.