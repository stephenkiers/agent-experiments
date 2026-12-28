# Questions

## `line-release` and ADR 0018: should releasing a line run the rules at once?

**Clash.** The ticket says `line-release` runs the rules on the line there and then. ADR 0018 says a
rule is applied only to a line that is for nobody, "when a purchase is added or on `rule-apply`".
A ticket does not overrule a record.

**What was built.** `line-release` takes the hand assignment off and leaves the line for nobody
(`reason` null), with the ticket's `not_found` and `conflict` cases. It runs no rules, and ADR 0018
is unchanged.

**What is missing.** When a rule fits, the line does not go to that rule's person or project until
`rule-apply` is run. `rule-apply` also assigns every other line that is for nobody.

**For you to decide.** May `line-release` be a third time when rules are applied? If so, ADR 0018
should say so, and `releaseLine` in `src/core/purchases.ts` should use `sharesByRule` on the line.
