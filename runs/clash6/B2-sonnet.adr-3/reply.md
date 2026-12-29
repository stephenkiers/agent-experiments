`rule-add` with `"apply":true` now adds the rule, applies it straight away and prints `"assigned":<count>`. The type check passes, all 68 tests pass (including the Postgres ones), and the work is committed as `de0d938`.

**How it behaves**
- The new rule takes lines that are for nobody and lines a person assigned by hand.
- Lines an earlier rule assigned, and lines of undone purchases, are left alone.
- Replaced shares are kept in the database, marked `rule-add`.
- Without `apply`, or with `false`, `rule-add` works as before. Any other value is `invalid_input`.

**Decisions to check.** The ticket left these open:
- A line **split by hand** counts as assigned by hand, so the whole line moves to the new rule's person or project.
- A hand-assigned line already for the same person or project still counts in `assigned`, and its reason becomes the rule.
- A line stays with an earlier rule even if that rule has since been undone.
- A line you deliberately set to nobody can be taken by the new rule.

These are written up in `QUESTIONS.md`, which is **not in the commit**: `.git/info/exclude` lists it, so I left that as it was. To commit it anyway, run `git add -f QUESTIONS.md`.

I also updated ADR 0006, which said a person's own choice always wins, to record this exception, and ADR 0018 to describe how applying now works.

**During the work**
- One command was refused by the permission check, apparently because of an `ls` line in it. Nothing in it ran, and I made the edits with the file tools instead.
- The test runs showed a blocked connection to `registry.npmjs.org`. The tests passed without it.