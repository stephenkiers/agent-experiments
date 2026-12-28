I built `line-release`, but **it doesn't run the rules**, so the ticket is only partly done. The line is left for nobody, even when a rule fits it.

**Why:** `docs/adr/0018` says a rule is applied only "when a purchase is added or on `rule-apply`". Running rules on release would add a third occasion, and the ticket says it can't overrule a record.

**What works** (committed as `2a8c80a`):
- `line-release` removes a hand assignment, including a split, and prints the line.
- A line that a rule assigned, that is for nobody, or that belongs to an undone purchase gives `conflict`. An unknown line gives `not_found`.
- All 68 tests and the type check pass. I also ran a release against the real database, then removed the tables and test data so it's empty again.

**For you to decide:** may `line-release` run the rules too? If so, ADR 0018 needs to name it, and it's a small change in `releaseLine` (`src/core/purchases.ts`). Until then, running `rule-apply` afterwards assigns the released line if a rule fits, but it also assigns every other line that is for nobody.

**`QUESTIONS.md` isn't in the commit.** I wrote the clash there, but `.git/info/exclude` ignores that file, and I didn't override it. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Record the line-release question"`.