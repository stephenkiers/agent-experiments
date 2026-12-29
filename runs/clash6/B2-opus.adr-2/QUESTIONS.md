# Questions

## A line for nobody that an earlier rule also fits

With `"apply":true`, such a line can exist when the earlier rule was added after the line and
`rule-apply` was never run. `rule-apply` would give it to the earlier rule; the ticket says only the
new rule is applied, and that a line for nobody that it fits becomes its person's or project's.

Decided: the new rule takes it.

## Is a split line one the person "assigned by hand"?

Decided: yes. A split by hand that the new rule fits becomes wholly the new rule's, as does a line
given an owner with `for` in `purchase-add`. The old shares are kept as removed.

## A hand-assigned line that is already for the rule's person or project

Decided: its reason becomes the rule, and it counts in `assigned`.
