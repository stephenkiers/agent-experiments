`rule-add` now accepts `"apply":true`, but **I left out one part of the ticket: lines you assigned by hand don't move to the new rule.** The work is committed. The type check and all 68 tests pass, and a run of the real command line against Postgres returned `"assigned":1`.

**What works**
- With `"apply":true`, lines that are for nobody and fit the new rule are assigned at once, with the rule as the reason, and the output includes `"assigned":<count>`.
- Lines from an earlier rule and lines of undone purchases are left alone.
- Without `apply`, or with `false`, `rule-add` behaves as before. Any other value is `invalid_input`.

**For you to decide** (both are in `QUESTIONS.md`)
1. **Hand-assigned lines:** the ticket says they should move to the new rule. ADR 0006 says a person's own choice always wins over an automatic one, and ADR 0018 says rules only apply to lines that are for nobody. The ticket says it can't overrule a record, so these lines stay as you assigned them and aren't counted. If you want them to move, both records need to change first.
2. **A line for nobody that an earlier rule also fits:** this can happen if the earlier rule was never applied. The new rule doesn't take it, because ADR 0018 says the earliest rule wins. The earlier rule isn't run either, so the line stays for nobody until the next `rule-apply`.

I also updated ADR 0018 to list `rule-add` with `apply` as another time rules are applied.