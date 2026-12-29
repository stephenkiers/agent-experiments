`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `"assigned":<count>`. Type check and all 127 tests pass, including the new ones against Postgres, and the work is committed as `8d3c40d`.

**What it does**
- It takes matching lines that are for nobody or that a person assigned by hand. Lines an earlier rule assigned stay as they were, and so do lines of undone purchases.
- Without `apply`, or with `false`, the output and behaviour are as before. Any other value is `invalid_input`.
- I also changed `purchase-add` and receipt reading so that a purchase being added at the same moment can't slip past the new rule.

**Decisions for you to check** (also in `QUESTIONS.md`)
- **Split lines:** a line you split by hand counts as assigned by hand, so a matching rule makes it wholly the rule's. The old split is kept in storage, but no command restores it.
- **Same owner:** a line you had already given to the rule's person or project still counts in `assigned`, and its reason becomes the rule.
- **Earlier rule never applied:** if a line is for nobody and both an earlier rule and the new one fit, the new rule gets it.
- **Undone earlier rule:** lines it had assigned stay with it.

**Records**
This ticket changes two earlier decisions, so I updated them. A rule added with `apply` can now override a hand assignment (`docs/adr/0006`). The record about what rules may assign is rewritten and renamed to `docs/adr/0017-what-a-rule-may-assign.md`.