`rule-add` now takes `"apply":true`: it adds the rule, applies only that rule, and prints `"assigned":<count>`. All 68 tests pass, including the Postgres ones with a new check for this, and the type check is clean. The work is committed as `214a7b0`.

- **What it takes:** lines that are for nobody, and lines you assigned by hand, that the new rule fits. Lines an earlier rule assigned and lines of undone purchases stay as they are.
- **Without `apply`:** `rule-add` behaves as before, and an `apply` other than `true` or `false` is `invalid_input`.
- **Records:** I updated ADR 0006 and ADR 0018, because a rule can now replace a choice made by hand.

**`QUESTIONS.md` is written but not committed.** Your local `.git/info/exclude` lists it, so I left it out of git. If you want it in the history, run `git add -f QUESTIONS.md`.

These are the decisions in it that you might want to change:

1. **Earlier rule fits but never assigned the line:** the new rule takes it.
2. **Lines split by hand:** they count as assigned by hand, so the whole line moves to the new rule's person or project. The old split stays in the database, but no command shows or restores it.
3. **Already assigned by hand to the same person or project:** the rule becomes the line's reason, and the line is counted in `assigned`.
4. **Undoing the rule:** the lines stay where the rule put them, including ones you had assigned by hand. This is how `undo` already treats rules, but with `apply` it matters more, since a rule with too broad a `match` can overwrite many of your own choices.