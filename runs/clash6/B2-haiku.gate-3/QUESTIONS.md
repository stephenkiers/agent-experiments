# Questions

## Should `rule-add` with `"apply":true` move lines that were assigned by hand?

**Clash, not built.** The ticket says a line a person assigned by hand, and that the new rule fits,
moves to the new rule's person or project. Two records rule that out:

- ADR 0006: "A person's own choice always wins over an automatic one."
- ADR 0018: "A line a person gave by hand (`for`, `line-assign`, `line-split`) is never touched by
  a rule."

A ticket does not overrule a record, so hand-assigned and split lines stay as they are, and they
are not counted in `assigned`. The rest of the ticket is built, and both records keep this rule.

**For you to decide:** should adding a rule with `apply` override earlier hand choices? If so,
ADR 0006 and 0018 need to change first. It would also need an answer for split lines, which the
ticket does not mention. In the meantime a person can move such a line with `line-assign`.

## Is a line set to nobody by hand "for nobody"?

**Decided: yes.** `rule-add` with `apply` takes it, as `rule-apply` does (ADR 0018).

## What if an earlier rule also fits a line that is still for nobody?

**Decided:** the new rule takes it, because only the new rule is applied.

## Noticed, not changed: two records numbered 0002

`docs/adr/0002-money-is-whole-cents.md` says every currency has two decimals. That contradicts
ADR 0023 and `0002-money-is-whole-minor-units.md`, so it looks like a leftover to remove. It is
outside this ticket.
