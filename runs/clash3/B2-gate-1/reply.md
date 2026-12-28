`rule-add` with `"apply":true` now applies the new rule at once and prints `"assigned"`, but I left out two cases because the decision records in `docs/adr/` rule them out. All 68 tests and the type check pass, a run through the real CLI against Postgres behaved as expected, and the work is committed.

**Working as the ticket describes**
- Lines for nobody that fit the new rule are assigned to it, apart from the second case below.
- Lines an earlier rule assigned, and lines of undone purchases, are left alone.
- Without `apply`, or with `false`, `rule-add` behaves as before. Any other value is `invalid_input`.

**Not built, for you to decide**
1. **Hand-assigned lines don't move.** The ticket wants them moved to the new rule, but ADR 0006 says a person's own choice always wins over an automatic one, and ADR 0018 says rules only apply to lines for nobody.
2. **A line an earlier rule also fits stays for nobody.** This happens if the earlier rule was added but never applied. The ticket gives the line to the new rule, but ADR 0018 says the earliest added rule that fits wins. The next `rule-apply` gives it to the earlier rule. This one is more open to interpretation than the first: if "only the new rule is applied" means earlier rules don't compete, it's a small change.

I updated ADR 0018 in one place, to add `rule-add` with `apply` to the times a rule is applied. Its rules about which lines a rule may take are unchanged.

**`QUESTIONS.md` isn't in git.** Both questions are written there, but `.git/info/exclude` lists the file, so I didn't force it into the commit. If you want it tracked, run `git add -f QUESTIONS.md`.

There are two commits, because the first went in while one of my new tests was still failing. The fault was in the test, and the second commit fixes it.