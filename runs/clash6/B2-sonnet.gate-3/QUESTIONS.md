# Questions

## B2: should `rule-add` with `apply` move lines a person assigned by hand? (not built)

The ticket says a line assigned by hand, which the new rule fits, moves to the rule's person or
project. ADR 0006 says a person's own choice always wins over an automatic one, and ADR 0018 says
a rule is applied only to a line that is for nobody. A ticket does not overrule a record, so this
part is **not built**: such lines keep the person's choice, and `assigned` does not count them.
Neither record's rule on this was changed.

To have it, decide that ADR 0006 and ADR 0018 should allow it. A way that needs no change to them:
the person clears those lines with `line-assign` before adding the rule with `apply`.

## B2: a line for nobody that an earlier rule also fits

This can happen when the earlier rule was added without being applied. The ticket says a line for
nobody that the new rule fits goes to the new rule "as `rule-apply` would have done", but
`rule-apply` would give it to the earlier rule (ADR 0018: the earliest added rule that fits wins),
and the ticket also says other rules are not run. Decided: the line stays for nobody and is not
counted; the next `rule-apply` gives it to the earlier rule.

## B2: ADR 0018 names when rules are applied

It listed adding a purchase and `rule-apply`. `rule-add` with `apply` was added to that list, as
the ticket's new moment. What a rule may take is unchanged.
