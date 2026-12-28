# Questions from "a new rule works straight away"

- **Is a split line "assigned by hand"?** Decided: yes, as its `reason` already says. A split line
  that the new rule fits becomes wholly for the rule's person or project.
- **A line already assigned by hand to the rule's own target?** Decided: the rule takes it too. Its
  reason becomes the rule, and it counts in `assigned`.
- **A line for nobody that an earlier rule also fits** (not yet applied)? Decided: the new rule
  takes it, since only the new rule is applied. `rule-apply` would have given it to the earlier one.
- **A line assigned by a rule that has since been undone?** Decided: it stays, as a line an earlier
  rule assigned.
- **Should undoing the new rule bring back the hand choices it replaced?** Decided: no. `undo` of a
  rule works as before and leaves lines as they are. The old shares are still stored.
