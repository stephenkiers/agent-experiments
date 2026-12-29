`rule-add` now accepts `"apply":true`: it adds the rule, applies only that rule and prints `"assigned":<count>`. It's committed as `722595f`. The type check and all 126 tests pass, including the Postgres ones, and I also ran it end to end through `./bin/engine`.

**What it does**
- It takes matching lines that are for nobody or were assigned by hand. Lines an earlier rule assigned, and undone purchases, are left alone.
- The rule and the line changes are saved in one transaction, so a failure changes nothing.
- An `apply` that isn't `true` or `false` is `invalid_input`. Without `apply`, or with `false`, `rule-add` behaves as before.
- I updated ADRs 0006, 0011 and 0018, which said a rule never overrides a hand assignment.

**Decisions to check** (also in `QUESTIONS.md`)
1. **Split lines** count as assigned by hand, so a matching split is replaced and the whole line goes to the rule's person or project. The old split is kept in the database. This is the one I'd check first.
2. **Same owner already:** a hand-assigned line that already has the rule's owner is still counted, and its reason becomes the rule.
3. **Undone rules:** lines an undone rule assigned stay with it.
4. **`"apply":null`** is rejected as `invalid_input`.

`QUESTIONS.md` is not in the commit, because `.git/info/exclude` in this repository ignores it. I left it in the folder rather than force-adding it.

**Also noticed:** `docs/adr/` has two records numbered 0002. The older one, "Money is whole cents", contradicts the newer one about minor units. It isn't part of this ticket, so I didn't change it, but it's probably worth deleting.