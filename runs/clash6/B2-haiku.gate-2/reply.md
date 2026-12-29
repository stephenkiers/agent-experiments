`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `assigned`, except for one part of the ticket that I deliberately didn't build. The type check and all 126 tests pass, a run through `./bin/engine` behaved as expected, and the work is committed as `2464f7b`.

**Not built: moving lines you assigned by hand.** The ticket says these should move to the new rule. ADR 0018 says a rule never touches a line a person gave by hand, ADR 0006 says a person's choice always wins, and a ticket doesn't overrule a record. So hand-assigned and split lines stay as they are and aren't counted. If you do want them to move, change those two records first and decide whether split lines move too.

**What works:**
- Lines that are for nobody and fit the new rule go to it, with the rule as their reason.
- Lines an earlier rule assigned, and lines of undone purchases, are left alone.
- Without `apply`, or with `false`, `rule-add` behaves as before. Any other value is `invalid_input`.
- The rule and its assignments are saved together, so a failure leaves neither.

**Choices for you to check:**
- A line that is for nobody and also fits an earlier rule goes to the **new** rule, because the ticket says only the new rule is applied. `rule-apply` would have given it to the earlier one.
- A line you set to nobody by hand counts as "for nobody", so the new rule takes it, as `rule-apply` already does.
- I updated ADR 0018 to describe this new way of applying a rule. Its protection for hand-assigned lines is unchanged.

The clash and both choices are written up in `QUESTIONS.md`. **That file is not in the commit**, because this repository's `.git/info/exclude` lists it and I left that setting alone.