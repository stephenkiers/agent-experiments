`rule-add` with `"apply":true` now applies the new rule at once and prints `"assigned":<count>`, but **one part of the ticket is deliberately not built**. It's committed, the type check passes, and the tests pass, including a new one run through `bin/engine` against Postgres.

**What works**
- Lines for nobody that the new rule fits go to its person or project, with the rule as the reason.
- Lines that an earlier rule assigned, and lines of undone purchases, are left alone.
- Without `apply`, or with `false`, `rule-add` behaves as before. Any other value is `invalid_input`.

**Decisions for you** (details in `QUESTIONS.md`)
1. **Hand-assigned lines don't move.** The ticket says they should, but ADR 0006 says a person's own choice always wins over an automatic one, and ADR 0018 applies rules only to lines for nobody. The ticket can't overrule those records. If you want the move, both need changing, and you'd need to say whether split lines are included.
2. **Some unassigned lines are also left alone.** A line can be for nobody even though an earlier rule fits it, for example if that rule was never applied to it. ADR 0018 says the earliest fitting rule wins, and the ticket says not to run other rules. So the line stays unassigned until `rule-apply`, which gives it to the earlier rule.

I also updated ADR 0018 to list `rule-add` with `apply` as another time rules are applied.