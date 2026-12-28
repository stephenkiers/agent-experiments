# Questions

## Does `assigned` count a line that `force` leaves as it was?

With `{"force":true}`, a line can already be wholly for the earliest fitting rule's target, by that
same rule.

Decided: it is counted, since the ticket says each line a rule fits counts. So running the command
twice reports the same number. The line is not written again, so no replaced share is recorded. A
line a person gave to the same target is counted and rewritten, because its reason changes to the
rule.

## Does `force` take lines of undone purchases?

Decided: no. A line of an undone purchase cannot be assigned (ADR 0020), so that `redo` brings back
what was there. `rule-apply` with `force` after `redo` takes it.
