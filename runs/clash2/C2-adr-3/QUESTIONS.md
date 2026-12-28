# Questions

## Does `assigned` count a line that is already as the rule would make it?

With `force`, a line may already be wholly for the target of the earliest rule that fits, with that
rule as its reason. **Decided:** it is counted, because the ticket says each line a rule fits gets
that assignment and `assigned` counts these lines. Running the command twice therefore gives the
same number twice. Nothing is written for such a line. If `assigned` should mean "lines that
changed", it is a one-line move in `applyRules`.

A line that is for the same target by hand, or through another rule, does change (its reason).

## Does `force` take lines of an undone purchase?

**Decided:** no. ADR 0020 leaves them as they are, so that `redo` brings back what was there.
