# Questions

## `line-release`: a third time the rules run

ADR 0018 said a rule is applied when a purchase is added or on `rule-apply`. `line-release` also
applies the rules. This goes against nothing the record decided: the person's choice is taken off
by the person, so the rule still only acts on a line that is for nobody, and ADR 0006 still holds.
**Decided:** built it and brought ADR 0018 up to date.
