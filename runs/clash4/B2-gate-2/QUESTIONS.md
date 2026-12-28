# Questions for the person

## 1. Lines assigned by hand (not built: clashes with ADR 0006)

The ticket says a line assigned by hand, that the new rule fits, moves to the rule's person or
project. ADR 0006 says "a person's own choice always wins over an automatic one", and an
assignment with a rule as its reason is an automatic one. (ADR 0018 also applies rules only to
lines that are for nobody.)

**Decided:** not built. `rule-add` with `apply` leaves hand-assigned and hand-split lines as they are,
and does not count them. Today they can be moved one at a time with `line-assign`, which records the
move as done by hand.

**For you:** should adding a rule override earlier hand choices? If so, ADR 0006 and ADR 0018 need
to change first.

## 2. A line for nobody that an earlier rule also fits (partly not built: clashes with ADR 0018)

The ticket says a line for nobody that the new rule fits goes to the new rule. Such a line can also
fit an earlier rule that has not been applied to it (the rule was added without `apply`, or the line
was since set to nobody). ADR 0018 says the earliest added rule that fits wins. The ticket also says
other rules are not run.

**Decided:** the line stays for nobody and is not counted. The next `rule-apply` gives it to the
earlier rule.

**For you:** should the newest rule take such lines instead?

## 3. Applying at `rule-add` and ADR 0018

ADR 0018 named two moments when rules are applied: adding a purchase and `rule-apply`.

**Decided:** I read its "only" as limiting which lines a rule may take, not as forbidding a third
moment. I added `rule-add` with `apply` to the record. Lines for nobody and the earliest-rule order
work as before.
