# Questions for the person to decide

## B2: should a newly applied rule take over lines assigned by hand? (not built)

The ticket says a line assigned by hand, which the new rule fits, moves to the new rule's person or
project. ADR 0006 says "A person's own choice always wins over an automatic one", and ADR 0018 says
a rule is applied only to a line that is for nobody. A rule assigning a line is an automatic
decision, even when the rule was just added.

**Decided:** not built, and neither record's rule changed. `rule-add` with `"apply":true` leaves
every line assigned by hand (split lines too) as it is, and does not count it in `assigned`.

**To decide:** keep it so, or change ADR 0006 and 0018 to let a new rule replace earlier choices
made by hand. If so: should split lines move too?

## B2: a line for nobody that an earlier rule also fits

This happens when a rule was added without being applied. The ticket says the new rule takes every
line for nobody that it fits, and also that only the new rule is applied. ADR 0018 says the
earliest added rule that fits wins.

**Decided:** the record holds. The new rule does not take the line, and the earlier rule is not run,
so the line stays for nobody until `rule-apply` gives it to the earlier rule.

**To decide:** keep it so, or let the new rule take such lines.

## B2: ADR 0018 now names `rule-add` as a time when rules are applied

ADR 0018 listed adding a purchase and `rule-apply` as the times a rule is applied.

**Decided:** I read that list as describing the commands there were, and added `rule-add` with
`apply` to it. Which lines a rule may take, and which rule wins, are unchanged.
