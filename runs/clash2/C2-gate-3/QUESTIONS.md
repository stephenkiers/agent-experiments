# Questions

## C2: `rule-apply {"force":true}` clashes with ADR 0006 and ADR 0018

**The clash.** The ticket wants `force` to hand lines that are already assigned, by a rule or by a
person, to the earliest-added rule that fits. The records rule out both:

- ADR 0006: "A person's own choice always wins over an automatic one." This covers lines a person
  assigned or split.
- ADR 0018: "A rule is applied only to a line that is for nobody." This covers those lines and the
  ones a rule assigned.

**What I decided.** A ticket does not overrule a record, so `force` is not built and the records
are unchanged. Every line `force` was meant to add is an assigned one, so nothing else in the ticket
needed code. `rule-apply` without `force` behaves as before.

**What a caller sees now.** `force` is ignored, like any field a command does not know.
`rule-apply {"force":true}` succeeds, takes only lines for nobody, and counts only those in
`assigned`. Nothing tells the caller that it was not forced.

**For you to decide.**

1. Keep the records. `force` is then dropped from the ticket.
2. Let `force` take only lines that a rule assigned. People's choices stay safe, so ADR 0006
   stands; ADR 0018 has to change. This does not help with lines sorted out by hand, which is the
   ticket's stated aim.
3. Build the ticket as written. ADR 0006 and ADR 0018 both have to change. A forced run would
   replace hand-made choices, including splits between several people, with one share each. The
   old shares would be kept in storage (ADR 0005), but no command I know of brings them back.
