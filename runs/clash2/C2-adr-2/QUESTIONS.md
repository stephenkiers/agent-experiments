# Questions

## `rule-apply` with `force`

1. **Is a line counted in `assigned` when the rule that would take it already has it?**
   Decided: yes. The ticket says each line a rule fits becomes that rule's and that `assigned`
   counts these lines too. So a second forced run reports the same number. Nothing is rewritten for
   such a line, so no replaced share is recorded for it. If `assigned` should mean "lines that
   changed", the count moves below that check in `applyRules`.

2. **Should `force` really override a person's own choice, splits included?**
   Decided: yes, as the ticket says. It goes against the earlier record that a person's choice
   always wins (ADR 0006), which now names this exception. The replaced shares are kept in the
   database, but no command brings them back.
