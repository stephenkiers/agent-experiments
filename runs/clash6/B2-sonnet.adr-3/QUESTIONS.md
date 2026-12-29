# Questions and what was decided

## `rule-add` with `"apply":true`

- **Is a line split by hand one "assigned by hand"?** Yes. It moves wholly to the new rule's person
  or project. The split is kept as replaced shares.
- **A hand-assigned line already for the same person or project as the new rule?** The rule takes it:
  its reason becomes the rule, and it counts in `assigned`.
- **A line assigned by a rule that has since been undone?** It stays with that rule, since an earlier
  rule assigned it.
- **A line a person made for nobody (`line-assign` with no target)?** It is for nobody, so the new
  rule takes it, as `rule-apply` would.
