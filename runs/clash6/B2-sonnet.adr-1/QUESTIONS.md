# Questions and what was decided

## `rule-add` with `apply`

- **A line split by hand, and the new rule fits it. Does it move?** Yes. A split is an assignment
  made by hand, so the whole line goes to the rule's person or project. The old shares are kept as
  replaced records, but no command brings them back.
- **A line already assigned by hand to the rule's own person or project?** It takes the rule as its
  reason and is counted in `assigned`.
- **A line a person set to nobody?** It is for nobody, so the rule takes it, as `rule-apply` would.
- **A line assigned by a rule that has since been undone?** It stays. The line is still assigned by
  that earlier rule.
- **A line for nobody that an earlier rule also fits?** The new rule takes it, because only the new
  rule is applied.
- **Should undoing the rule give back the hand choices it replaced?** No. Undoing a rule keeps the
  lines it assigned, as before.
