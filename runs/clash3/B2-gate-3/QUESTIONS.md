# Questions

## B2: should `rule-add` with `apply` move lines that were assigned by hand? (not built)

The ticket asks that a line assigned by hand, and fitting the new rule, moves to the rule's person
or project. ADR 0006 says "A person's own choice always wins over an automatic one", and a ticket
does not overrule a record.

**Decided:** not built. Lines assigned or split by hand stay as they are and are not counted in
`assigned`. ADR 0006 is unchanged.

**For you to decide:** should adding a rule with `apply` count as a newer choice by the person that
may replace their earlier ones? If so, ADR 0006 has to say so, as does ADR 0018. It would also need
an answer for split lines.

## B2: a line for nobody that an earlier rule also fits (not built)

This happens when the earlier rule was added without being applied, or the line was unassigned by
hand. The ticket says a line for nobody that the new rule fits goes to the new rule. ADR 0018 says
"the earliest added rule that fits wins".

**Decided:** the new rule does not take such a line. It stays for nobody, because the ticket also
says other rules are not run; the next `rule-apply` gives it to the earlier rule.

**For you to decide:** should the new rule take it instead? If so, ADR 0018 has to change.
