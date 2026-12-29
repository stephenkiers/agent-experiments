# Questions, and what was decided

Nobody could be asked while this was built.

## `rule-add` with `apply`

1. **Does a line that was split by hand move too?** Yes. A split is something a person assigned by hand,
   so the whole line goes to the new rule's person or project. The split is marked as replaced and kept.
2. **A line that is for nobody, which an older rule also fits (it was never applied to it): who gets it?**
   The new rule. The ticket says such a line becomes the new rule's, and that other rules are not run.
3. **A line a person had already assigned to the same person or project: does it count?** Yes. Its reason
   becomes the new rule, so it is one of the lines the rule took and is counted in `assigned`.
4. **A line assigned by a rule that has since been undone?** It stays. It was assigned by an earlier
   rule, not by hand.
