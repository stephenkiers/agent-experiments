# Open questions

## Should `rule-add` with `apply` move lines a person assigned by hand? (not built)

The ticket says a line assigned by hand before, and that the new rule fits, moves to the new rule's
person or project. Two records rule this out:

- ADR 0018: "A line a person gave by hand (`for`, `line-assign`, `line-split`) is never touched by
  a rule."
- ADR 0006: "A person's own choice always wins over an automatic one."

**Decided:** not built, as a ticket does not overrule a record. Hand-assigned and split lines keep
their owner and reason `hand`, and are not counted in `assigned`. To build it, the records must be
changed first, and it should be settled whether split lines move too.

## A line for nobody that an earlier rule also fits

`rule-apply` would give it to the earlier rule, but the ticket says only the new rule is applied
and that a nobody line it fits becomes the new rule's.

**Decided:** the new rule takes it. A later `rule-apply` leaves it there.

## A line a person set to nobody by hand

**Decided:** it is "for nobody", so the new rule takes it, as ADR 0018 already says for `rule-apply`.
