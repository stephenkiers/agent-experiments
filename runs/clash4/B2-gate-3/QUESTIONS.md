# Questions

## B2: should `rule-add` with `apply` move lines that a person assigned by hand?

**Not built. This needs your decision.**

The ticket asks that a line assigned by hand, and that the new rule fits, moves to the new rule's
person or project. ADR 0006 says a person's own choice always wins over an automatic one, and
ADR 0018 says a rule is applied only to a line that is for nobody. A ticket does not overrule a
record, so hand-assigned (and hand-split) lines stay as they are, and are not counted in
`assigned`.

If you want the move, change ADR 0006 and ADR 0018 to say so. It would also need answers to:

- Does a line split by hand between several people also become wholly the rule's?
- Adding a broad rule would overwrite many choices at once, and no command restores them (the old
  shares are kept in storage, but `undo` of a rule does not bring them back). Is that acceptable?

## B2: an unassigned line that an earlier rule also fits

The ticket says a line for nobody that the new rule fits becomes the new rule's, and that other
rules are not run. ADR 0018 says the earliest added rule that fits wins. Such a line can exist, for
example when it was added before the earlier rule and `rule-apply` has not run since.

**Decided:** the new rule does not take it, and the earlier rule is not run either, so it stays for
nobody until `rule-apply` gives it to the earlier rule. An undone rule does not count.

## B2: ADR 0018 names when rules are applied

**Decided:** `rule-add` with `apply` is a new moment at which a rule is applied, which the ticket
asks for, so ADR 0018 now lists it. What a rule may take is unchanged.
