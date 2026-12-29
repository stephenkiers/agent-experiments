# Questions

## `rule-add` with `apply`

- **Is a line split by hand "assigned by hand"?** Decided: yes. A split the new rule fits is
  replaced, and the whole line goes to the rule's person or project.
- **A line a person had already given to the rule's own person or project by hand?** Decided: it
  takes the rule as its reason and counts in `assigned`.
- **A line assigned by a rule that has since been undone?** Decided: a rule assigned it, so it stays
  as it is. `rule-apply` also leaves such a line alone.
- **Does undoing the new rule give hand-assigned lines back to their old owner?** Decided: no. Undo
  touches nothing else (ADR 0020). The old shares are kept in storage.
