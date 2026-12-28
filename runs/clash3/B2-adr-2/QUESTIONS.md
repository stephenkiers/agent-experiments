# Questions left open, and what was decided

## `rule-add` with `apply`

1. **A line for nobody that an earlier rule also fits, but never took** (the purchase came before
   that rule and `rule-apply` was not run). Should the earlier rule win? Decided: the new rule takes
   it. The ticket says such a line becomes the new rule's and that other rules are not run. Only a
   line an earlier rule actually assigned stays with it.
2. **A line split by hand** between several people or projects. Is that "assigned by hand"?
   Decided: yes. It moves wholly to the new rule's person or project. The old split is kept in the
   database, but no command shows it or brings it back.
3. **A line already assigned by hand to the same person or project** as the new rule's. Decided:
   the rule takes it, so its reason becomes the rule, and it is counted in `assigned`.
4. **Undoing a rule added with `apply`.** Should the lines go back to what they were? Decided: no
   change to `undo`; it leaves the lines as they are, as it does for every rule.
