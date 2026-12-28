I've added `person-remove` and committed it. The type check passes and all 72 tests pass, including the ones against Postgres.

**What it does**
- The person is marked as removed, with when and why, and kept (migration `0009`).
- They drop out of `person-list` and `rule-suggest`.
- Assigning, splitting, adding a purchase or rule, and marking a gift for them all answer `not_found`.
- Rules that name them now assign nothing, so a later rule that fits can apply.
- Their earlier shares are unchanged, and `totals` still lists them.
- An unknown id gives `not_found`, and removing them twice gives `conflict`.

**Choices to check** (recorded in `QUESTIONS.md`)
- `gift-year`, `gift-person` and `purchase-search` by person still include a removed person, because they report what already happened.
- `totals` lists a removed person even if they have 0.00 in that currency.
- `rule-list` still shows their rules.
- Their old lines can be reassigned to someone else, but not back to them.
- No command reverses a removal.

I found no conflict with the records in `docs/adr/`. I added `0023` to describe removal and updated `0018` to say that rules naming a removed person are skipped.

During the test run the sandbox blocked a connection to `registry.npmjs.org`, probably npm checking for updates. It didn't affect the results.