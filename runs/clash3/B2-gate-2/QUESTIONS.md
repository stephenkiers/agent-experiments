# Questions for the person

## B2: should `rule-add` with `apply` move lines that were assigned by hand?

**Not built. It needs your decision.**

The ticket says a line a person assigned by hand, and that the new rule fits, moves to the new
rule's person or project. ADR 0006 says "A person's own choice always wins over an automatic one",
and ADR 0018 says a rule is applied only to a line that is for nobody. A ticket does not overrule a
record, so lines assigned by hand (including split lines) keep what they have, and are not counted
in `assigned`.

If you want the ticket's behaviour, ADR 0006 and ADR 0018 have to change first. It is worth saying
then whether split lines move too, since moving one would replace the whole split. To move single
lines today, use `line-assign`, which records them as chosen by hand.

## B2: a line for nobody that an earlier rule also fits

This happens when the earlier rule was added without `apply` and `rule-apply` has not run since, or
when the line was unassigned by hand. The ticket says a line for nobody that the new rule fits
becomes the new rule's. It also says only the new rule is applied. ADR 0018 says the earliest added
rule that fits wins.

**Decided:** the new rule does not take such a line, and the earlier rule is not run, so the line
stays for nobody. The next `rule-apply` gives it to the earlier rule.
