# Questions and what was decided

## `rule-apply` with `force`

1. **Does `assigned` count a line that is already assigned by the very rule that fits it?**
   Yes. The ticket says each line a rule fits becomes that rule's and that `assigned` counts these
   lines, so running it twice gives the same number. Nothing is rewritten for such a line. If you
   want "number of lines that changed" instead, it is a one-line change in `src/core/rules.ts`.
2. **Does `force` override choices made by hand, split lines included?** Yes: the ticket says "a
   rule or a person". This is an exception to "a person's own choice always wins", so ADR 0006 and
   0018 now say so. There is no command that puts the replaced shares back, though they are kept in
   the database.
3. **Are lines of undone purchases taken?** No. An undone purchase is left as it is (ADR 0020).
4. **What if `force` is not `true` or `false`?** It is `invalid_input`.
