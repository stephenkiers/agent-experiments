`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `"assigned"`. **One bullet of the ticket is not built:** lines you assigned by hand do not move to the new rule. The work is committed as `aeb2008`, the type check is clean and all 124 tests pass, including the Postgres ones. I also ran `./bin/engine` end to end in a temporary schema, which I dropped afterwards.

**What works**
- Lines that are for nobody and fit the new rule go to its person or project, with the rule as their reason. Only the new rule is run.
- Lines from earlier rules, split lines and lines of undone purchases are left alone.
- An `apply` other than `true` or `false` (including `null`) is `invalid_input`. Without `apply`, `rule-add` behaves as before.
- The rule and its assignments are saved in one transaction, so a failure leaves neither.
- I updated ADR 0018 to list `rule-add` as a third place where rules are used.

**For you to decide**

Moving hand-assigned lines clashes with ADR 0006 ("a person's own choice always wins over an automatic one") and ADR 0018 (a rule never touches a hand-assigned line). The ticket says not to overrule a record, so those lines stay put. If you want them to move, both records need changing first, and you'd need to say whether split lines move too. Until then, `line-assign` moves a line.

**Choices I made**
- A line you set to nobody by hand counts as "for nobody", so the new rule takes it, as `rule-apply` would.
- If an earlier rule also fits a line that is still unassigned, the new rule takes it.

**`QUESTIONS.md` is not in the commit.** I wrote the clash and these choices there, but `.git/info/exclude` tells git to ignore that file, and I didn't force it in.

I also noticed that `docs/adr/0002-money-is-whole-cents.md` looks like a leftover: it contradicts the newer money records (the other 0002 and 0023). I left it as it is.