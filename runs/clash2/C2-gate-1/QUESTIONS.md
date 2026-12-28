# Questions

## C2: `rule-apply {"force":true}` clashes with two records — not built

The ticket asks `force` to take lines that are already for somebody. Records rule that out, and a
ticket does not overrule a record, so neither record was changed.

| Lines `force` would take | Ruled out by |
|---|---|
| Assigned by a person | ADR 0006: "A person's own choice always wins over an automatic one." |
| Assigned by a person or by a rule | ADR 0018: "A rule is applied only to a line that is for nobody, when a purchase is added or on `rule-apply`". |

**What the engine does now:** `rule-apply {"force":true}` is accepted and behaves exactly like
`rule-apply`: it takes only lines that are for nobody, and `assigned` counts only those. `force`
is ignored like any unknown field, so its value is not checked. It gives no error or warning, so a
caller could think it took effect.

**The ticket's aim is not met:** lines sorted out by hand long ago stay as they are.

**For you to decide:**

1. May `force` replace choices made by hand? If yes, ADR 0006 and ADR 0018 both need new wording.
   The old shares would be kept as replaced (ADR 0005).
2. If not, may `force` re-apply rules to lines that a rule assigned? Only ADR 0018 needs new
   wording. The effect is small: rules never change and the earliest one wins, so such a line
   would move only in cases like an earlier rule being undone and redone, or the line's own rule
   being undone while another rule fits.
3. Until then, should `force: true` fail with an error instead of being ignored?
