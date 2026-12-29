`rule-add` with `"apply":true` now adds the rule, applies only that rule in the same transaction, and prints `"assigned":<count>`. The type check and all 128 tests pass, including the Postgres ones, and the work is committed.

**What it does**
- The new rule takes lines that are for nobody, and lines you assigned by hand, if it fits them.
- Lines assigned by an earlier rule and lines of undone purchases are left alone.
- The earlier hand assignment is kept, marked as replaced.
- Without `apply`, or with `false`, the output is as before. Any other value is `invalid_input`.

**One change beyond the ticket:** if a purchase was being added at the same moment, it could miss the new rule. To stop that, the two now wait for each other, which meant reordering two steps in `src/core/purchases.ts`.

**Decisions to check** (the ticket didn't settle these):
- A line you had **split** by hand also moves, whole, to the new rule's person or project.
- A line that is for nobody goes to the new rule, even if an older rule that was never applied also fits it.
- A line already assigned by hand to the same person or project gets the rule as its reason and is counted in `assigned`.
- A line assigned by a rule you later undid stays where it is.

These are written up in `QUESTIONS.md`, which is **not in the commit** because `.git/info/exclude` ignores it. I left that setting alone; `git add -f QUESTIONS.md` will include it if you want it in git.

I also updated decision records 0006 and 0017 and renamed 0017, since adding a rule can now change lines, including ones you set by hand.

The sandbox blocked a connection to `registry.npmjs.org` during the test runs, probably npm checking for updates. The tests didn't need it.