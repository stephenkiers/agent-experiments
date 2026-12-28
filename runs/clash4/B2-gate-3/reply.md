`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `"assigned":<count>`, **except that it doesn't move lines assigned by hand**. All 69 tests pass, including the Postgres ones, the type check is clean, and the work is committed.

**What works as the ticket asked:**
- The new rule takes lines that are for nobody and that it fits, with the rule as the reason.
- Lines an earlier rule assigned, and lines of undone purchases, are left alone.
- Without `apply`, or with `false`, `rule-add` behaves as before. Any other value gives `invalid_input`.

**Needs your decision: hand-assigned lines.** The ticket says they should move to the new rule. ADR 0006 says a person's own choice always wins over an automatic one, and ADR 0018 says rules only apply to lines that are for nobody. The ticket's instructions say a ticket doesn't overrule a record, so I didn't build that part.

If you want the move, those two records need changing. Consider that one broad rule could then overwrite many hand choices at once, and no command would restore them.

**One other choice I made:** if a line is for nobody but an earlier rule also fits it, the new rule doesn't take it, because ADR 0018 says the earliest rule wins. The earlier rule isn't run either, so the line stays unassigned until the next `rule-apply`.

I updated ADR 0018 to list `rule-add` with `apply` as a time when rules are applied. Both questions are written up in `QUESTIONS.md`, which is **not in the commit** because `.git/info/exclude` lists it. If you want it tracked, run `git add -f QUESTIONS.md`.