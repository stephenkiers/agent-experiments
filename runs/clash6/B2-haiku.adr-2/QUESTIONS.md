# Questions, and what was decided

## `rule-add` with `"apply": true`

1. **Does a split line count as one assigned by hand?** Yes. A split is made by a person, so the new
   rule takes it and the line becomes wholly the rule's owner's. The split is kept in the history.
2. **What about a line assigned by hand to the same person or project the rule names?** It is taken
   too: its reason becomes the rule, and it counts in `assigned`.
3. **Does a line stay with an earlier rule that has since been undone?** Yes. Undoing a rule leaves
   its lines with their owner and reason (ADR 0020), so they are still lines an earlier rule gave.
4. **Which other lines are taken or left?** Lines of purchases removed as duplicates are left alone,
   like undone ones. Returned lines, gifts and purchases with an open duplicate case are not special.
5. **Is `"apply": null` the same as leaving it out?** No. It is neither `true` nor `false`, so it is
   `invalid_input`.
