# Questions

## `rule-apply` with `force`

- **Does `assigned` count a line that the winning rule already held?** Yes. The ticket says each
  assigned line that a rule fits is taken and counted, so running it twice gives the same number.
  Such a line's shares are not written again, as nothing about it changes. If the number should
  mean "lines that changed", it is a one-line change.
- **Should lines split between several people be taken too?** Yes: they are lines a person made for
  somebody. A rule that fits replaces the whole split.
- **Lines of undone purchases?** Left alone, as they cannot be assigned (ADR 0020).
- **A `force` that is not `true` or `false`?** `invalid_input`.
