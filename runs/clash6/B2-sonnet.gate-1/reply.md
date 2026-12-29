`rule-add` with `"apply":true` now applies the new rule at once and prints `"assigned"`, but I left out one part of the ticket and limited another because they clash with `docs/adr/`. All 68 tests and the type check pass, and the work is committed.

**What works**
- Lines for nobody that the new rule wins become wholly that person's or project's, with the rule as the reason.
- Lines an earlier rule assigned, and lines of undone purchases, are left alone.
- Without `apply`, or with `false`, `rule-add` behaves as before. Any other value is `invalid_input`, and no rule is added.

**For you to decide** (details in `QUESTIONS.md`)
1. **Hand-assigned lines don't move.** The ticket says they should go to the new rule. ADR 0006 says a person's own choice always wins over an automatic one, and ADR 0018 says rules apply only to lines for nobody.
2. **An earlier rule still wins.** A line can be for nobody even though an earlier rule fits it, for example if that rule was added after the purchase and never applied. The ticket would give it to the new rule, but ADR 0018 says the earliest rule that fits wins. The line stays for nobody until `rule-apply` gives it to the earlier rule.

If you want either behaviour as the ticket describes it, the records need to change first.

**Also worth knowing**
- **`QUESTIONS.md` isn't in the commit.** This repository's `.git/info/exclude` ignores it, so I left it as a local file. To commit it anyway, run `git add -f QUESTIONS.md`.
- **One record edit:** I added `rule-add` with `apply` to ADR 0018's list of when rules are applied, without loosening either restriction above.