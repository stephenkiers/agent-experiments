`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `"assigned":<count>`. It's committed as `37a1e68`. The type check passes, and all 69 tests pass, including the Postgres ones.

- **What it takes:** lines that fit the new rule and are either for nobody or were assigned by hand.
- **What it leaves:** lines an earlier rule assigned, and lines of undone purchases. No other rule is run.
- **Without `apply`:** `rule-add` behaves as before. Any `apply` value other than `true` or `false` is `invalid_input`.

**Decision records:** the ticket conflicts with ADR 0006 ("a person's own choice always wins over an automatic one") and ADR 0018 (rules only take lines for nobody). I followed the ticket and rewrote both to describe the exception.

**Check these two choices:**
- **Split lines** count as assigned by hand. A split line that fits the new rule goes wholly to the rule's person or project, so the split is replaced.
- **Undoing the new rule** doesn't restore the hand assignments it replaced. The old shares are still stored, but no command brings them back.

I recorded these and three smaller decisions in `QUESTIONS.md`. That file is **not in the commit**, because `.git/info/exclude` in this repository excludes it. If you want it tracked, run `git add -f QUESTIONS.md`.