# Questions

## B2: should `rule-add` with `apply` take lines a person assigned by hand? (not built)

The ticket says a line assigned by hand, that the new rule fits, moves to the new rule's person or
project. ADR 0006 says "A person's own choice always wins over an automatic one", and ADR 0018
says a rule is applied only to a line that is for nobody. A ticket does not overrule a record.

**Decided:** not built. Hand-assigned and hand-split lines stay as they are and are not counted in
`assigned`. ADR 0006 is unchanged.

**For you to decide:** if adding a rule with `apply` should count as the person's newer choice,
change ADR 0006 and ADR 0018, and say whether it also covers hand splits.

## B2: a line for nobody that an earlier rule also fits

This happens when the earlier rule was never applied, or the line was cleared by hand since.
`rule-apply` would give it to the earlier rule, but the ticket says the new rule takes it and other
rules are not run.

**Decided:** the new rule takes it, as the ticket says. I read "the earliest added rule that fits
wins" (ADR 0018) as choosing among rules that are run together. If it should hold here too, such a
line would instead be left for nobody until `rule-apply`.

## B2: record brought up to date

ADR 0018 now names `rule-add` with `apply` as a third time a rule is applied, to lines for nobody.
