# Questions

## Should a new rule move lines that a person assigned by hand? (not built)

The ticket asks that `rule-add` with `"apply":true` also moves a line the person had assigned by
hand, when the new rule fits it. The records rule this out: ADR 0018 says a line a person gave by
hand (`for`, `line-assign`, `line-split`) is never touched by a rule, and ADR 0006 says a person's
own choice always wins over an automatic one.

**Decided:** that part is not built and those records are unchanged. Hand-assigned and split lines
keep their owners and are not counted in `assigned`.

**For you to decide:** should adding a rule with `apply` override earlier hand choices? If so,
ADR 0018 (and possibly 0006) must change, and it needs settling whether split lines move too.

## Does ADR 0018 need rewording?

It says a rule is used in two places. `apply` is a third use with the same limits. It is recorded
in ADR 0024, and 0018 is left as it was because it is the record the ticket clashes with. You may
want to fold 0024 into it.

## A line for nobody that an earlier rule also fits

Such a line can exist (set to nobody by hand, or not yet reached by `rule-apply`). The ticket says
only the new rule is applied and a nobody line it fits becomes its own.

**Decided:** the new rule takes it. "Stays with the earlier rule" is read as covering lines an
earlier rule has actually assigned.
