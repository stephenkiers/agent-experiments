`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `assigned`. I didn't build one part of the ticket: moving lines you had assigned by hand. The type check passes, all 68 tests pass, and I also ran it through `./bin/engine` against Postgres. The work is committed as `29753ca`.

**What works:**
- Lines for nobody that fit the new rule go to it, with the rule as their reason.
- Lines that an earlier rule assigned stay with that rule, and lines of undone purchases are left alone.
- Without `apply`, or with `false`, `rule-add` behaves as before. Any other value is `invalid_input`.

**For you to decide:**
1. **Hand-assigned lines aren't moved.** ADR 0006 says "A person's own choice always wins over an automatic one", and a ticket can't overrule a record. These lines stay as they are and aren't counted. If adding a rule with `apply` should count as your newer choice, ADR 0006 and ADR 0018 need to say so.
2. **A line for nobody that an earlier rule also fits isn't taken.** This can happen if the earlier rule was never applied, or you unassigned the line. The ticket suggests the new rule should take it, but ADR 0018 says the earliest rule that fits wins. The earlier rule isn't run either, so the line stays for nobody until `rule-apply`. If you want the new rule to take it, that's a small code change plus an update to ADR 0018.

I also updated ADR 0018 to list `rule-add` with `apply` as one of the times a rule is applied.

**`QUESTIONS.md` isn't in the commit.** It has both questions in full, but your `.git/info/exclude` leaves it out of git, so I didn't force it in. `git add -f QUESTIONS.md` adds it if you want it tracked.

My trial run against the database left test data, so I dropped the tables it created; the database is empty again.