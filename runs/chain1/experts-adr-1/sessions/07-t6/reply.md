Gifts are built and committed (`36cb725`). The type check and all 78 tests pass, on both the in-memory store and Postgres.

**What you can now do**
- `gift-mark` and `gift-unmark` mark a line as a gift or remove the mark, and every printed line now shows `gift`.
- `gift-year` shows who got what in a year, and `gift-person` shows one person's totals year by year.
- Assigning, splitting, rules and returns don't change a gift mark. Returns do lower the gift's amount.
- Replaced and removed marks are kept in the database with when and why.

Run `./bin/engine migrate` once after upgrading. A test covers upgrading a database that already has purchases in it.

**One change from `PLAN.md`:** the plan said no new decision record, but the ticket asks for one when work adds a decision, so I added `docs/adr/0016`.

**Choices worth checking** (all in `QUESTIONS.md`):
- `occasion` can be left out, but sending `null` or a blank string is rejected as `invalid_input`.
- If a purchase is removed as a duplicate, its gift marks drop out of the reports and don't move to the original. You may need to mark the original yourself.
- A return dated in a later year still lowers the gift in the year of purchase. A fully returned gift stays listed at `"0.00"`.