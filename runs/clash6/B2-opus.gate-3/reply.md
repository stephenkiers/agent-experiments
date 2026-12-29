`rule-add` with `"apply":true` now applies the new rule at once and prints `assigned`, but **I left out two things the ticket asks for, because the records in `docs/adr/` rule them out**. All 127 tests pass, including the Postgres ones, and the work is committed as `541ded4`.

**What works**
- The new rule takes lines that are for nobody and that it fits, with the rule as the reason.
- Lines already assigned by an earlier rule, and lines of undone purchases, are left alone.
- Without `apply`, or with `false`, `rule-add` behaves as before. Any other value is `invalid_input`.

**Left out, for you to decide**
1. **Lines you assigned by hand don't move.** The ticket wants the new rule to take them over. Record 0006 says a person's own choice always wins over an automatic one, and 0017 limits rules to lines for nobody. `line-assign` still moves them one at a time.
2. **A line that an earlier rule also fits stays for nobody.** This can happen if the earlier rule was added without `apply`. The ticket says the new rule should take the line, but 0017 says the rule added first wins. `rule-apply` will give it to the earlier rule.

**One judgement call to check:** record 0017 said "Adding a rule changes no line". I read the new opt-in `apply` as a new decision rather than something that sentence forbids, so I updated the record. If you meant it as a firm ban, `apply` should come out.

These questions are written up in `QUESTIONS.md` in this folder. **That file isn't in the commit**, because your `.git/info/exclude` lists it and I didn't force it in. If you want it tracked, run `git add -f QUESTIONS.md`.