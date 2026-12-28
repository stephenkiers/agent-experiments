`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `assigned`. I built all of the ticket except one part, and committed it. Type-checking passes, all 68 tests pass, and a run through `./bin/engine` against the real database behaved as expected.

**Not built: moving lines assigned by hand.** The ticket says these should move to the new rule. ADR 0006 says "A person's own choice always wins over an automatic one", and the instructions say a ticket doesn't overrule a record. Lines assigned or split by hand stay as they are and aren't counted in `assigned`. If you want them to move, ADR 0006 and ADR 0018 need to change first.

**What works:**
- Lines that are for nobody and fit the new rule go to it, with the rule as their reason.
- Lines an earlier rule assigned stay with that rule, and lines of undone purchases are left alone.
- Without `apply`, or with `false`, `rule-add` behaves as before. Any other value is `invalid_input`.

**One choice to check:** a line can be for nobody even though an earlier rule fits it, for example if that rule was never applied. I gave it to the new rule, as the ticket says, although `rule-apply` would have given it to the earlier one. I updated ADR 0018 to say so.

**`QUESTIONS.md` is not in the commit.** Your local `.git/info/exclude` ignores it, so it's only on disk in this folder. It covers both points above.

After the smoke run I dropped the tables, so the database is empty again. The sandbox also blocked one connection to `registry.npmjs.org` during the test run, probably npm's update check. The tests passed without it.