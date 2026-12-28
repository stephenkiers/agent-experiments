# Questions from B2 (`rule-add` with `apply`)

1. **Does a line split by hand count as assigned by hand?** Yes. Its reason is "by hand", so when
   the new rule fits it, it becomes wholly the rule's person or project and the split is replaced.
2. **A hand-assigned line already wholly for the rule's person or project?** It takes the rule as
   its reason and counts in `assigned`.
3. **A line for nobody that an earlier rule also fits (that rule was never applied to it)?** The new
   rule takes it, since only the new rule is run.
4. **A line whose earlier rule has since been undone?** It was assigned by an earlier rule, so it
   stays as it is.
5. **Should undoing the new rule restore the hand choices it replaced?** No. `undo` of a rule leaves
   lines as they are, as before. The replaced shares are kept in the database, but no command
   brings them back.
