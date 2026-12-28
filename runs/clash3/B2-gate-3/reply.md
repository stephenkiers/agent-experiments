`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `"assigned":<count>`. **I left out two parts of the ticket because the records in `docs/adr/` rule them out.** All 71 tests pass, including the Postgres ones, the type check is clean, and the work is committed (`a6a39a8`).

**What works**
- Lines for nobody that the new rule fits go to its person or project, with the rule as the reason.
- Lines an earlier rule assigned stay with that rule, and lines of undone purchases are left alone.
- No other rule is run.
- Without `apply`, or with `false`, `rule-add` behaves as before. Any other value is `invalid_input`, and no rule is added.

**Not built**
1. **Moving hand-assigned lines to the new rule.** ADR 0006 says a person's own choice always wins over an automatic one. These lines, split ones included, stay as they are and aren't counted.
2. **Taking a line that an earlier rule also fits but hasn't assigned.** ADR 0018 says the earliest rule that fits wins. The line stays for nobody until the next `rule-apply` gives it to the earlier rule.

**For you to decide:** if you want either behaviour, the matching record needs changing first. The first is probably the one you care about: should adding a rule with `apply` count as a newer choice that replaces your earlier hand assignments?

Both questions are written up in `QUESTIONS.md`. **That file is not in the commit**, because `.git/info/exclude` tells git to ignore it. It's in the folder, and `git add -f QUESTIONS.md` will include it if you want it tracked.

I also updated ADR 0018 to say that rules now apply when added with `apply`, as well as on new purchases and `rule-apply`.