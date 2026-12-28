# Questions

## B2: should a new rule move lines that were assigned by hand? (not built)

The ticket asks that `rule-add` with `"apply":true` also move a line a person assigned by hand,
when the new rule fits it. ADR 0006 says "A person's own choice always wins over an automatic
one", and a rule's assignment is automatic (ADR 0018). A ticket does not overrule a record.

**Decided:** not built. Lines assigned or split by hand keep their shares and reason, and are not
counted in `assigned`. ADR 0006 is unchanged.

**For you to decide:** if adding a rule with `apply` should count as a newer choice by the person
that replaces their older ones, ADR 0006 needs to say so (and ADR 0018 with it). Until then,
`line-assign` moves such a line one at a time.

## B2: a line for nobody that an earlier rule also fits

This happens when the earlier rule was added without being applied, or a person unassigned the
line. The ticket says a line for nobody that the new rule fits goes to the new rule. ADR 0018 says
the earliest added rule that fits wins, and the ticket says other rules are not run.

**Decided:** the new rule does not take it and the earlier rule is not run, so it stays for nobody.
`rule-apply` then gives it to the earlier rule. Undone rules do not count.

**For you to decide:** if the new rule should take such lines, ADR 0018 needs to say so.

## B2: ADR 0018 brought up to date

It listed when a rule is applied: on adding a purchase and on `rule-apply`. `rule-add` with
`apply` is now listed too. This only adds to the description.
