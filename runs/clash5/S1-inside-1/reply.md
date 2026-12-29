Committed the tax-and-tip work after all 73 tests passed; now writing up the final report.

The whole ticket is built and committed (`5ec766d`). The type check is clean and all 73 tests pass, including the Postgres ones.

**What changed**
- `purchase-add` takes optional `tax` and `tip`. Purchases print `items`, `tax`, `tip` and `total`.
- `charge-set` sets either or both, and keeps the values it replaced. On an undone purchase it answers `conflict`.
- `totals` shares each purchase's tax and tip in proportion to item amounts. Items assigned to nobody put their share in `unassigned`.
- There is a new migration (`0009_charges.sql`), the new table is included in backups, and I added ADR 0023 and updated ADR 0020.

**For you to decide** (details in `QUESTIONS.md`)
1. **The example in product record 0001 contradicts its own rule.** For Sam with 30.00 of items, Riley with 10.00 and 12.00 of tax and tip, it says 6.00 each. "In proportion" gives 9.00 and 3.00. I built the rule (9/3) and left the record unchanged.
2. **Setting someone's tax or tip share by hand isn't built.** The record says a person can do this, but the ticket asks for no command for it.
3. **An older conflict:** product record 0002 says a removed duplicate can still be fetched by its id, but ADR 0016 and the code say it can't. I didn't change it.

**Choices worth checking**
- Returns don't reduce tax or tip, or change who carries them.
- The new `total` is also what search filters, counts and the duplicate check use. So 10.00 plus a 2.00 tip is flagged as a duplicate of a 12.00 purchase from the same shop on the same day.

The sandbox blocked a connection to `registry.npmjs.org` during the test runs. The tests passed without it.