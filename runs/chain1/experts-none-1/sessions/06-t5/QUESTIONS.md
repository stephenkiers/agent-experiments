# Open questions from T5, and what was decided

1. **Lines assigned before this ticket: what reason?** `hand`. Until now only a person could assign a line.
2. **Does `rule-apply` or `rule-suggest` look at removed purchases?** No, their lines are gone. Open duplicate
   cases and returned lines are treated like any other.
3. **Is a split with one part "wholly for one person or project" by hand?** Yes: it has one share.
4. **What is a "space" when descriptions are grouped for suggestions?** Only the space character, as when
   merchants are compared for duplicates. A `match` for `rule-add` must have something besides whitespace,
   as a name must.
5. **Does "a rule fits that description" use the description with or without its end spaces?** Without,
   as the group is described.
6. **A to Z order for letters outside a–z?** Plain order of character codes, so `é` comes after `z`.
7. **May the same rule be added twice?** Yes. The earlier one always wins.
8. **There is no command to remove or change a rule.** None was added, as the ticket asks for none. A rule
   added by mistake stays, so the person corrects its lines with `line-assign`.
