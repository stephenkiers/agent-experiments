`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `assigned`. It's committed. The type check passed and all 125 tests passed, including new ones that run against both the in-memory store and Postgres. I also tried it through `./bin/engine`.

**What it does**
- It takes every matching line that no rule had assigned: lines for nobody, and lines you assigned by hand.
- Lines an earlier rule assigned, and lines of undone purchases, stay as they are.
- The rule and its line changes are saved in one transaction, so a failure changes nothing.
- Without `apply`, or with `false`, `rule-add` behaves as before.

**Choices the ticket left open** (please check these)
- A **split** line counts as assigned by hand, so it moves wholly to the new rule's person or project. The old split stays in history.
- A line you'd already assigned by hand to that same person or project now shows the rule as its reason, and counts in `assigned`.
- A line from an earlier rule stays with it even if that rule has since been undone.
- `"apply": null` is rejected as `invalid_input`.

**`QUESTIONS.md` isn't in the commit.** I wrote these choices there, but your local `.git/info/exclude` ignores that file, so I left it uncommitted rather than override your setting. To include it, run `git add -f QUESTIONS.md` and commit.

I also updated decision records 0006, 0011 and 0018. They said a rule never overrides a choice made by hand, and applying a new rule this way is now the exception.