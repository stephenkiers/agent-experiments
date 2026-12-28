# Questions for the person

## C2: `rule-apply {"force":true}` clashes with two records. Should the records change?

**What the ticket asks.** With `force`, `rule-apply` also takes lines that are already for
somebody, "whether a rule or a person made them so".

**What the records say.**

- ADR 0006: "A person's own choice always wins over an automatic one." This rules out a rule
  taking a line that a person assigned or split.
- ADR 0018: "A rule is applied only to a line that is for nobody, when a purchase is added or on
  `rule-apply`". This rules out a rule taking any assigned line, including one that another rule
  assigned.

**What I decided.** A ticket does not overrule a record, so I did not build `force`, and I changed
no record and no code. Between them the two records cover every line `force` would add, so nothing
of it was left to build. `rule-apply` does what it did before.

**Take care.** `force` is an unknown field, so it is ignored, as the command contract says.
`rule-apply {"force":true}` succeeds and only takes lines that are for nobody. Nothing tells the
caller that no assigned line was looked at.

**What you can choose.**

1. **Keep the records.** Drop `force` from the ticket.
2. **Let `force` take rule-assigned lines only.** ADR 0018 has to change; ADR 0006 stays. This does
   little for the ticket's aim: the earliest-added rule wins, so a rule added late never takes a
   line from an older rule that is still in place. A line would move only when the rules in force
   had changed by `undo` or `redo`, for example when the line's rule was undone and another fits.
   It does not help with lines sorted by hand.
3. **Build the ticket as written.** ADR 0006 and ADR 0018 both have to change. `force` would then
   replace choices people made by hand, splits included. The old shares are kept as replaced
   (ADR 0005), but I know of no command that brings them back.

If you choose 2 or 3, change the records first, or say in the ticket that they are to change.
