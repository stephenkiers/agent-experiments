# Open questions, and what was decided

## Does `assigned` count a line that the same rule already holds?

With `force`, a line may already be wholly for the target of the earliest rule that fits, because
that same rule put it there.

**Decided:** it is counted. The ticket says each line that is already for somebody and that a rule
fits is taken, and that `assigned` counts these lines. So running `rule-apply {"force":true}` twice
gives the same number both times. Nothing is rewritten for such a line, so no history is added.

A line that a person gave to that same target is also counted, and its reason changes from hand to
rule.

## Does `force` reach lines of undone purchases?

**Decided:** no. They are left as they are, as `line-assign` and `line-split` leave them, so that
bringing the purchase back brings back what was there.
