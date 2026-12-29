`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `"assigned":<count>`. It's committed, all 126 tests pass (including the Postgres ones), and I checked it through `./bin/engine` as well.

**What it does with `apply`:**
- The new rule takes every line it fits that is for nobody, or that a person assigned or split.
- Lines an earlier rule assigned, and lines of undone purchases, are left alone.
- Without `apply`, or with `false`, `rule-add` behaves as before. Any other value is `invalid_input`.

**Decisions to check** (the first three are in `QUESTIONS.md`):
- **Earlier rule never applied:** if a line is for nobody and both an earlier rule and the new one fit it, the new rule takes it, because only the new rule is applied.
- **Split lines:** a line split by hand counts as assigned by hand, so it becomes wholly the new rule's. The old shares are kept as removed.
- **Already the right owner:** a hand-assigned line that is already for the rule's person or project changes its reason to the rule and counts in `assigned`.
- **Undoing the rule:** lines it moved stay with it, as with any undone rule. Their earlier hand assignment doesn't come back.

**Other changes:**
- **Purchases added at the same moment:** `purchase-add` now takes its lock before reading the rules, so a purchase can't slip past a rule that is being applied. No test covers two of these running at once.
- **Decision records:** I updated `docs/adr/0017`, and also `0006`, which said a person's own choice always beats an automatic one. It now says that adding a rule with `apply` is a newer choice by that person, so it replaces the earlier one.