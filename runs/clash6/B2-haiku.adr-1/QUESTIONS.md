# Questions

## B2: rule-add with apply

1. **Do split lines count as "assigned by hand"?** Decided: yes. A split the new rule fits is
   replaced, and the whole line goes to the rule's person or project. The old split is kept in the
   database.
2. **Is a hand-assigned line that already has the rule's owner "taken"?** Decided: yes. Its reason
   becomes the rule and it counts in `assigned`.
3. **Does a line given by an undone rule stay with it?** Decided: yes. It is still a line an
   earlier rule assigned.
4. **Is `"apply":null` allowed?** Decided: no, it is `invalid_input`, since it is not `true` or
   `false`.
