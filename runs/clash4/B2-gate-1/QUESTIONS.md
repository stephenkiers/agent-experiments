# Questions for the person to decide

## B2: should a new rule move lines that were assigned by hand? (not built)

The ticket asks that `rule-add` with `"apply":true` also move a line a person assigned by hand, when
the new rule fits it. ADR 0006 says "A person's own choice always wins over an automatic one", and
ADR 0018 says a rule is applied only to a line that is for nobody. A ticket does not overrule a
record, so this part is not built: such lines, split lines included, stay as they are and are not
counted in `assigned`.

If you do want it, ADR 0006 and 0018 need to change. Also to settle then: whether it covers split
lines, which are choices made by hand too.

## B2: a line for nobody that an earlier rule also fits

This happens when the earlier rule was added without being applied, or the line was unassigned by
hand since. The ticket says a line for nobody that the new rule fits goes to the new rule, as
`rule-apply` would have done, and that other rules are not run. But `rule-apply` would give this line
to the earlier rule, and ADR 0018 says the earliest added rule that fits wins.

Decided: the record holds. The line stays for nobody (the earlier rule is not run either) and is not
counted; `rule-apply` gives it to the earlier rule. If the new rule should take it instead, ADR 0018
needs to change.

## B2: ADR 0018 was edited

It listed the moments when rules are applied. `rule-add` with `apply` was added to that list, with
what "earliest wins" means there. What the record protects is unchanged.
