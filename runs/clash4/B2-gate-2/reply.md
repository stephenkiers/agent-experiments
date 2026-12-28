`rule-add` with `"apply":true` now adds the rule, applies it straight away and prints `"assigned":<count>`. I left out two parts of the ticket because the records in `docs/adr/` rule them out. All 68 tests pass, including the Postgres ones, the type check is clean, and the work is committed.

**What works**
- Lines for nobody that the new rule wins are assigned to it, with the rule as their reason.
- Lines already assigned and lines of undone purchases are left alone, and no other rule is run.
- Without `apply`, or with `false`, `rule-add` behaves as before. Any other value is `invalid_input`.

**Not built, for you to decide**
1. **Hand-assigned lines don't move to the new rule.** ADR 0006 says a person's own choice always wins over an automatic one. If adding a rule should override earlier hand choices, ADR 0006 and ADR 0018 need to change first.
2. **A line for nobody that an older rule also fits stays for nobody.** The ticket would give it to the new rule, but ADR 0018 says the earliest rule that fits wins. The next `rule-apply` gives it to the older rule.

**One reading to check:** ADR 0018 said rules are applied when a purchase is added or on `rule-apply`. I took its "only" to limit which lines a rule may take, not when rules can run, so I added `rule-add` with `apply` to that record. If you meant it to limit when too, this feature clashes with it.

All three are written up in `QUESTIONS.md`. That file is **not in the commit**, because your `.git/info/exclude` ignores it and I didn't override that.

The sandbox also blocked a connection to `registry.npmjs.org` while the tests and type check ran. Both still passed.