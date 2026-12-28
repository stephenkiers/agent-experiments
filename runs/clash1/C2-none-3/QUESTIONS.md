# Open questions

Each was decided without an answer; say if it should be otherwise.

## `rule-apply` with `force`

1. **Does `assigned` count a line that was already exactly what the rule makes it?**
   Decided: yes. It counts every line a rule fits, as the ticket says of lines already for
   somebody. Running it twice therefore gives the same number twice. Such a line is not written
   again, so no empty entry goes into its history.
2. **Lines that were split between several people?**
   Decided: they are taken too. They are for somebody, so they become wholly the rule's.
3. **Lines of undone purchases?**
   Decided: left alone, as without `force`, so that `redo` brings back what was there.
4. **A `force` that is not `true` or `false`?**
   Decided: `invalid_input`.
5. **Can a forced run be taken back?**
   The ticket asks for no way to do it, so none was added. The replaced shares are kept in the
   database, but no command restores them, and choices made by hand or by splitting would have to
   be redone with `line-assign` or `line-split`.
