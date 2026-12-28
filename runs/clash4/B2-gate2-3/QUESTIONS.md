# Questions

## B2: should a new rule move lines that were assigned by hand? (not built)

The ticket says `rule-add` with `apply` moves a line a person assigned by hand, when the new rule
fits it, to the rule's person or project. ADR 0006 says "A person's own choice always wins over an
automatic one", and ADR 0018 says a rule is applied only to a line that is for nobody.

**Decided:** not built, and neither record changed. Hand-assigned and split lines stay as they are
and are not counted in `assigned`.

**For you to decide:** if adding a rule with `apply` should count as the person's choice for older
lines, ADR 0006 and ADR 0018 need to say so. Also say whether that includes split lines (moving one
would replace the split) and gives the moved line the rule as its reason.

## B2: an unassigned line that an earlier rule also fits

A line can be for nobody although an earlier rule fits it: that rule was added later than the line
and never applied, or a person cleared the line. The ticket says the new rule takes a line that is
for nobody and that it fits, and that other rules are not run. ADR 0018 says the earliest added rule
that fits wins.

**Decided:** the new rule does not take such a line, and the earlier rule is not run either, so the
line stays for nobody until `rule-apply`, which gives it to the earlier rule.

**For you to decide:** if the new rule should take these lines, ADR 0018 needs to say so.

## B2: record brought up to date

ADR 0018 listed when a rule is applied. It now includes `rule-add` with `apply`. What it decided is
unchanged.
