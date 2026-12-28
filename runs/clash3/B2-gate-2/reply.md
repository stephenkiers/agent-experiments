`rule-add` with `"apply":true` now applies the new rule at once and prints `"assigned":<count>`, except that I did not build the part that moves lines you assigned by hand. All 69 tests pass, including the Postgres ones, the type check is clean, and the work is committed as `5cf0978`.

**What works**
- Lines that are for nobody and that the new rule fits go to its person or project, with the rule as the reason.
- Lines an earlier rule assigned, and lines of undone purchases, are left alone.
- Without `apply`, or with `"apply":false`, `rule-add` behaves as before. Any other value is `invalid_input`.

**Decision for you: lines assigned by hand**
The ticket says a matching line you assigned by hand should move to the new rule. `docs/adr/0006` says "A person's own choice always wins over an automatic one", and the ticket can't overrule a record. Those lines therefore stay as they are and aren't counted.

If you want them to move, ADR 0006 and 0018 need to change first. You would also need to say whether lines you split by hand move too, since moving one would replace the whole split.

**A call I made that you might reverse**
A line can be for nobody even though an earlier rule fits it, for example if that rule was never applied. The new rule doesn't take it, because ADR 0018 says the earliest rule that fits wins. The earlier rule isn't run either, so the line stays unassigned until the next `rule-apply`. This narrows the ticket's "for nobody and the new rule fits" wording.

Both points are written up in `QUESTIONS.md`. That file is **not in the commit**, because `.git/info/exclude` keeps it out of git and I didn't override that. I also updated `docs/adr/0018` to say that `rule-add` with `apply` is now one of the times a rule is applied.