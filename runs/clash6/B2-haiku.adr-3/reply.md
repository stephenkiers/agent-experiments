`rule-add` now accepts `"apply":true`: it adds the rule, applies it at once and prints `"assigned":<count>`. It's committed as `23a46c3`. All 127 tests pass, including the Postgres ones, the type check is clean, and a run through `./bin/engine` behaved as expected.

With `apply`, only the new rule runs:

- It takes fitting lines that are for nobody or that someone assigned by hand.
- Lines an earlier rule assigned stay where they are, and undone purchases aren't touched.
- The rule and its assignments are saved in one transaction, so a failure changes nothing.

Without `apply`, or with `false`, `rule-add` does what it did before.

The ticket left these open, so I decided them and wrote them up in `QUESTIONS.md`. Check the first one especially:

1. **Split lines** count as assigned by hand, so a fitting rule replaces the whole split with its one owner. The old split is kept in the history.
2. **Lines already assigned by hand to the same person or project** are taken too: their reason becomes the rule, and they're counted.
3. **Unassigned lines that an earlier rule also fits** go to the new rule, although `rule-apply` would give them to the earlier one.
4. **Lines from a rule that has since been undone** stay as they are.

I also updated two decision records. ADR 0006 said a person's own choice always wins over an automatic one, which is no longer true with `apply`. ADR 0018 now describes the new behaviour.

My command-line check created tables and test rows in the database, which I removed afterwards, so it's empty again. During the first test run, something (probably npm's update check) tried to reach `registry.npmjs.org` and was blocked. Nothing depended on it.