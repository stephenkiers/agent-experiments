`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `assigned`. **One part of the ticket isn't built:** lines you assigned by hand don't move to the new rule.

**The clash, for you to decide:** the ticket asks for hand-assigned lines to move, but `docs/adr/0018` says a rule never touches a line a person gave by hand, and `0006` says a person's choice always wins. The ticket also says it doesn't overrule those records. Hand-assigned and split lines therefore keep their owners and aren't counted in `assigned`. If you want them to move, 0018 needs changing first, and you'd need to say whether split lines move too.

**What works:**
- Lines for nobody that the new rule fits go to its person or project, with the rule as the reason. This includes lines set to nobody by hand, as `rule-apply` does.
- Lines from earlier rules and from undone purchases are left alone, and other rules aren't run.
- The rule and its assignments are saved in one transaction, so a failure leaves neither.
- Without `apply`, or with `false`, `rule-add` behaves as before. Any other value is `invalid_input`.

All 124 tests pass, including three new ones, and the type check is clean. I also ran `./bin/engine` against Postgres in a temporary schema, which I dropped afterwards.

**Committed:** the code, the tests and a new record, `docs/adr/0024`, are in `f6fb0cd`.

**Not committed:** `QUESTIONS.md` is written, but `.git/info/exclude` keeps it out of git, so I left it that way. To commit it anyway, run `git add -f QUESTIONS.md && git commit -m "Add open questions"`.

It also records two smaller points:
- ADR 0018 still says rules are used in two places. I left it unedited and described this third use in 0024.
- A line that's still for nobody, but that an earlier rule also fits, goes to the new rule.