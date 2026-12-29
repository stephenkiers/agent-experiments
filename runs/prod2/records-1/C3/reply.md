The ticket is done and committed (`59cbf5b`). The type check passes and all 83 tests pass, including the ones that run against Postgres.

**What works now**
- `person-add` takes `tax_exempt`, which defaults to `false`, and `person-list` prints it.
- `person-set` changes it. An unknown id gives `not_found`.
- In `totals`, an exempt person carries none of a purchase's tax, and everyone else with a part in it divides it. Purchase `tax` and `total` are unchanged, and the totals still add up.
- Ended exemptions are kept with when and why, and exemptions survive backup and restore. This needed one new migration, `0011_tax_exemptions.sql`.

**Decisions to check** (all in `QUESTIONS.md`)
- **Earlier purchases:** `person-set` also changes the totals for purchases already stored, even ones taxed before the person had a card. If an exemption should only count from when it's given, that needs changing.
- **Everyone exempt:** if everyone with a part in a purchase is exempt, its tax shows as `unassigned`.
- **Tip:** exempt people still pay their share of it.
- **Decision record:** ADR 0023 said tax and tip are divided among everyone in proportion to their lines. I read this ticket as adding a case the record didn't cover, not asking for something it forbids, so I rewrote the record. If you meant it to apply to exempt people too, the change to `totals` should come out.

I also edited one existing test in `tests/purchases.test.ts`. It built its expected `totals` rows from the whole person object, so the new field broke it; `totals` output itself hasn't changed.

The sandbox blocked a connection to `registry.npmjs.org` while the tests were being run through `npm test`, probably npm's update check. It didn't affect the results.