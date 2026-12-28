# Questions and what was decided

## rule-apply with force

1. **Does `assigned` count a line that was already that rule's?** Yes. The ticket says each line a
   rule fits, among those already assigned, becomes that rule's and is counted. So running the
   command twice gives the same count both times. Its shares are not written again. If you want
   only the lines that changed, that is a small change.
2. **Lines of undone purchases?** Left alone, even with `force`, so that `redo` brings back what
   was there (ADR 0020).
3. **A line that is for somebody and that no rule fits?** Left as it is, including one assigned by
   a rule that has since been undone.
4. **Split lines and choices made by hand?** Both are taken: the ticket says every line that is
   already for somebody. The replaced shares are kept in the database (ADR 0005), but no command
   brings them back.
