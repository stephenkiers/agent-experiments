# Questions and what was decided

## `rule-add` with `"apply": true` (ticket B2)

1. **Does a split line count as "assigned by hand"?** Decided: yes. A split line's reason is `hand`,
   so a new rule that fits it takes the whole line. The old split is kept in the history.
2. **A line already given by hand to the rule's own person or project?** Decided: it is taken too.
   Its reason becomes the rule, and it is counted in `assigned`.
3. **A line for nobody that an earlier rule also fits** (not applied yet, or set to nobody by hand).
   Decided: the new rule takes it, because only the new rule is applied. `rule-apply` would have
   given it to the earlier rule.
4. **A line given by a rule that has since been undone?** Decided: it stays, as it was still
   assigned by an earlier rule.
