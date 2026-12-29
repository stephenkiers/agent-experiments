# Questions for the person

## 1. Should `apply` move lines that were assigned by hand? (not built)

The ticket says that with `"apply":true`, a line assigned by hand that the new rule fits moves to the
rule's person or project. Two records rule this out:

- `docs/adr/0006`: "A person's own choice always wins over an automatic one."
- `docs/adr/0017`: a rule assigns a line "only when the line is for nobody at that moment".

**Decided:** not built. Lines assigned or split by hand stay as they are and are not counted in
`assigned`. Record 0006 and the "only for nobody" rule of 0017 are unchanged.

**To decide:** if adding a rule with `apply` should count as a newer choice by the person that
replaces their older one, records 0006 and 0017 need to say so. It would also need a decision on
split lines, and on how a person gets the old
assignment back (the replaced shares are kept, but no command restores them).

## 2. A line for nobody that both an earlier rule and the new rule fit

This happens when the earlier rule was added without being applied, or when the line was later set to
nobody. The ticket says such a line goes to the new rule, "as `rule-apply` would have done", but
`rule-apply` would give it to the earlier rule, and record 0017 says the one added first wins.

**Decided:** follow the record. The new rule does not take the line and, as only the new rule is
applied, it stays for nobody until `rule-apply` gives it to the earlier rule.

## 3. A sentence of record 0017 was changed

It said "Adding a rule changes no line", and listed only purchase-add and `rule-apply` as the times a
rule assigns. The ticket's main feature cannot be built with that wording.

**Decided:** I read it as describing `rule-add` as it was, not as forbidding an opt-in to apply, and
updated those sentences. Which lines a rule may take, and which rule wins, are unchanged. Please
confirm that this reading is right.
