# Questions

## B2: clashes with docs/adr/, for you to decide

The parts below were not built, and the clashing decisions in the records were left as they are.

### 1. Should `apply` move lines that a person assigned by hand?

- **Ticket:** a hand-assigned line that the new rule fits moves to the rule's person or project.
- **Records:** ADR 0006 says a person's own choice always wins over an automatic one, and that a rule
  assigning an item is automatic. ADR 0018 says a rule is applied only to a line that is for nobody.
- **Built:** hand-assigned lines, split ones included, stay as they are and are not counted in
  `assigned`.
- **To decide:** if adding a rule with `apply` should count as a person's choice about those lines,
  ADR 0006 and ADR 0018 need to say so.

### 2. Who takes a line for nobody that an earlier rule also fits?

This happens when the earlier rule was added after the purchase and never applied, or when the line
was made for nobody by hand.

- **Ticket:** a line for nobody that the new rule fits goes to the new rule, and only the new rule
  is applied.
- **Record:** ADR 0018 says the earliest added rule that fits wins.
- **Built:** the new rule does not take such a line, and the earlier rule is not run. The line stays
  for nobody until `rule-apply` gives it to the earlier rule.
- **To decide:** if the new rule should take it, ADR 0018 needs to say so.

## Other choices

- ADR 0018 listed when rules are applied, so `rule-add` with `apply` was added to that list.
